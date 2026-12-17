import os
import yfinance as yf
import pandas as pd
from strategies.strategy import EstructuraMercado
from backtest.engine import Backtester

# ============================ CONFIGURACIÓN ============================
SIMULATION_YEAR = 2026          # Año objetivo del reporte
SYMBOL = 'EURUSD=X'
BAR_HOURS = 4                   # 4H (resampleado desde 1H)
OB_LOOKBACK = 15                # velas 4H hacia atrás para buscar OB
SWING_N = 2                     # n_velas para swings (izq y der)
RR = 2.0                        # Riesgo:Beneficio
EMA_PERIOD = 200

# --- Sesión de entradas (UTC) ---
# Ajusta a TU "tarde" real:
#   Madrid invierno (CET):  13:00-19:00 UTC  -> (13, 19)
#   Madrid verano  (CEST):  12:00-18:00 UTC  -> (12, 18)
#   NY morning killzone:    11:00-15:00 UTC  -> (11, 15)
#   NY afternoon:           18:00-22:00 UTC  -> (18, 22)
SESSION_START_UTC = 12
SESSION_END_UTC = 18
# =======================================================================


def obtener_datos():
    """
    Descarga 1H de EURUSD (yfinance, ~730 días) y resamplea a 4H.
    Cachea en data/EURUSD_4H.csv.
    """
    os.makedirs('data', exist_ok=True)
    ruta_archivo = os.path.join('data', 'EURUSD_4H.csv')

    if os.path.exists(ruta_archivo):
        print(f"✅ Archivo encontrado: {ruta_archivo}")
        # index_col=0 evita depender del nombre (Date/Datetime/...)
        return pd.read_csv(ruta_archivo, index_col=0, parse_dates=True)

    print("⚠️ Archivo no encontrado. Descargando 1H de EURUSD (máx ~730 días)...")
    ticker_obj = yf.Ticker(SYMBOL)
    df_1h = ticker_obj.history(period='730d', interval='1h')

    if df_1h.empty:
        raise RuntimeError("No se pudieron descargar datos de yfinance.")

    if isinstance(df_1h.columns, pd.MultiIndex):
        df_1h.columns = df_1h.columns.get_level_values(0)
    df_1h = df_1h.rename(columns={
        'Open': 'open', 'High': 'high', 'Low': 'low',
        'Close': 'close', 'Volume': 'volume'
    })
    for c in ['Adj Close', 'Dividends', 'Stock Splits']:
        if c in df_1h.columns:
            df_1h = df_1h.drop(columns=[c])

    df_1h.index = pd.to_datetime(df_1h.index)
    if df_1h.index.tz is not None:
        df_1h.index = df_1h.index.tz_convert('UTC').tz_localize(None)

    df_4h = df_1h.resample('4h', closed='left', label='left').agg({
        'open': 'first', 'high': 'max', 'low': 'min',
        'close': 'last', 'volume': 'sum',
    }).dropna()

    # Nombre fijo para el índice en el CSV
    df_4h.index.name = 'Date'
    df_4h.to_csv(ruta_archivo, index_label='Date')
    print(f"✅ Datos 4H guardados: {len(df_4h)} velas.")
    print(f"   Rango: {df_4h.index.min()} → {df_4h.index.max()}")
    return df_4h


def ejecutar_backtest():
    df = obtener_datos()
    print(f"\nDatos cargados: {len(df)} velas 4H.")
    print(f"Rango: {df.index.min()} → {df.index.max()}")
    print(f"Simulación objetivo: {SIMULATION_YEAR}")
    print(f"Sesión de entradas (UTC): {SESSION_START_UTC}:00 → {SESSION_END_UTC}:00")

    # --- Warm-up check ---
    warmup_velas = 200  # EMA200 en 4H
    if len(df) < warmup_velas + 10:
        print(f"⚠️ Muy pocas velas ({len(df)}) para EMA{EMA_PERIOD} en 4H.")
        return

    # --- Detección de estructura ---
    print("\n🔍 Calculando Swings, BOS, FVGs y Order Blocks...")
    estructura = EstructuraMercado(df, n_velas=SWING_N)
    estructura.calcular_swings()
    estructura.detectar_bos()
    estructura.detectar_fvg()
    df_final = estructura.detectar_order_blocks(lookback=OB_LOOKBACK)

    # --- Diagnóstico por año ---
    print("\n📊 DIAGNÓSTICO POR AÑO:")
    for col in ['bos_bullish', 'bos_bearish', 'ob_bullish', 'ob_bearish']:
        s = df_final.groupby(df_final.index.year)[col].sum()
        print(f"\n{col}:")
        print(s if len(s) > 0 else "  (ninguno)")

    # --- Simulación ---
    print("\n--- 🚀 INICIANDO SIMULACIÓN 4H (con filtro de sesión) ---")
    backtester = Backtester(
        df_final,
        riesgo_beneficio=RR,
        session_start_utc=SESSION_START_UTC,
        session_end_utc=SESSION_END_UTC,
        bar_hours=BAR_HOURS,
        ema_period=EMA_PERIOD,
    )
    resultados = backtester.simular()

    if len(resultados) == 0:
        print("❌ No se encontraron operaciones con estas reglas.")
        return

    resultados['año'] = resultados['fecha'].dt.year
    print("\nTrades por año:")
    print(resultados['año'].value_counts().sort_index())
    print(f"Rango real de trades: {resultados['fecha'].min()} → {resultados['fecha'].max()}")

    # --- Reporte del año objetivo ---
    res_year = resultados[resultados['año'] == SIMULATION_YEAR]
    print(f"\n=== RESULTADOS {SIMULATION_YEAR} ===")

    if len(res_year) == 0:
        print(f"❌ No hay trades en {SIMULATION_YEAR}.")
        print(f"   Años disponibles: {sorted(resultados['año'].unique().tolist())}")
        print("   → Si tu año objetivo aún no está en los datos, espera o cambia SIMULATION_YEAR.")
        return

    ganadas = len(res_year[res_year['resultado'] == 'TP'])
    perdidas = len(res_year[res_year['resultado'] == 'SL'])
    win_rate = (ganadas / len(res_year)) * 100
    pnl_total = res_year['pnl'].sum()

    print(f"Total trades: {len(res_year)}")
    print(f"✅ TP: {ganadas}")
    print(f"❌ SL: {perdidas}")
    print(f"🎯 Win Rate: {win_rate:.2f}%")
    print(f"💰 PnL: {pnl_total:.2f} R")
    print(f"\nÚltimos 10 trades {SIMULATION_YEAR}:")
    print(res_year.tail(10))

    # Frecuencia semanal media (para validar "1-2 tardes/semana")
    if len(res_year) > 1:
        semanas = (res_year['fecha'].max() - res_year['fecha'].min()).days / 7
        print(f"\n📈 Frecuencia media: {len(res_year) / max(semanas, 1):.2f} trades/semana")


if __name__ == "__main__":
    ejecutar_backtest()