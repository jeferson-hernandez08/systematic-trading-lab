import os
import yfinance as yf
import pandas as pd
from strategies.strategy import EstructuraMercado
from backtest.engine import Backtester

# ============================ CONFIGURACIÓN ============================
SIMULATION_YEAR = 2026
SYMBOL = 'EURUSD=X'
BAR_HOURS = 4
OB_LOOKBACK = 15
SWING_N = 2
RR = 4.0                        # <-- CAMBIO: 1:2 → 1:4
EMA_PERIOD = 200

SESSION_START_UTC = 12
SESSION_END_UTC = 18

CONFIGS = [
    ('touch (baseline)',              dict(confirmacion_entrada='touch')),
    ('touch + daily_bias',            dict(confirmacion_entrada='touch', daily_bias_filter=True)),
    ('touch + ema_gap 0.3%',          dict(confirmacion_entrada='touch', ema_gap_min=0.003)),
    ('touch + bar_sl',                dict(confirmacion_entrada='touch', sl_mode='bar_extreme')),
    ('touch + daily_bias + ema_gap',  dict(confirmacion_entrada='touch',
                                           daily_bias_filter=True, ema_gap_min=0.003)),
]
# =======================================================================


def obtener_datos():
    os.makedirs('data', exist_ok=True)
    ruta_archivo = os.path.join('data', 'EURUSD_4H.csv')
    if os.path.exists(ruta_archivo):
        print(f"✅ Archivo encontrado: {ruta_archivo}")
        return pd.read_csv(ruta_archivo, index_col=0, parse_dates=True)

    print("⚠️ Archivo no encontrado. Descargando 1H de EURUSD (~730 días)...")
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

    df_4h.index.name = 'Date'
    df_4h.to_csv(ruta_archivo, index_label='Date')
    print(f"✅ Datos 4H guardados: {len(df_4h)} velas.")
    print(f"   Rango: {df_4h.index.min()} → {df_4h.index.max()}")
    return df_4h


def reportar_metricas(resultados, etiqueta, rr):
    if resultados is None or len(resultados) == 0:
        print(f"\n=== {etiqueta} ===\n  Sin trades.")
        return
    g = len(resultados[resultados['resultado'] == 'TP'])
    p = len(resultados[resultados['resultado'] == 'SL'])
    wr = g / len(resultados) * 100
    pnl = resultados['pnl'].sum()
    exp = pnl / len(resultados)
    breakeven = 1 / (1 + rr) * 100
    print(f"\n=== {etiqueta} (RR={rr}) ===")
    print(f"Trades: {len(resultados)} | TP: {g} | SL: {p}")
    print(f"WR: {wr:.2f}% (breakeven {breakeven:.1f}%) | "
          f"PnL: {pnl:.2f} R | Expectancy: {exp:.3f} R/trade")

    res = resultados.copy()
    res['año'] = res['fecha_entrada'].dt.year
    for año, grp in res.groupby('año'):
        g_a = len(grp[grp['resultado'] == 'TP'])
        wr_a = g_a / len(grp) * 100
        pnl_a = grp['pnl'].sum()
        print(f"  {año}: {len(grp):3d} trades | WR {wr_a:5.1f}% | PnL {pnl_a:+6.2f} R")


def diagnosticar_trades(resultados, etiqueta):
    if len(resultados) == 0:
        return
    print(f"\n--- Diagnóstico '{etiqueta}' ---")
    print("Por dirección:")
    for tipo in ['BUY', 'SELL']:
        grp = resultados[resultados['tipo'] == tipo]
        if len(grp) > 0:
            wr = len(grp[grp['resultado'] == 'TP']) / len(grp) * 100
            pnl = grp['pnl'].sum()
            print(f"  {tipo:4s}: {len(grp):3d} trades | WR {wr:5.1f}% | PnL {pnl:+6.2f} R")

    res = resultados.copy()
    res['hora_real'] = (res['fecha_entrada'] + pd.Timedelta(hours=4)).dt.hour
    print("Por hora real de entrada (UTC):")
    for hora, grp in res.groupby('hora_real'):
        wr = len(grp[grp['resultado'] == 'TP']) / len(grp) * 100
        pnl = grp['pnl'].sum()
        print(f"  {hora:02d}:00 → {len(grp):3d} trades | WR {wr:5.1f}% | PnL {pnl:+6.2f} R")


def ejecutar_backtest():
    df = obtener_datos()
    print(f"\nDatos: {len(df)} velas 4H ({df.index.min()} → {df.index.max()})")
    print(f"Simulación objetivo: {SIMULATION_YEAR} | "
          f"Sesión UTC: {SESSION_START_UTC}:00-{SESSION_END_UTC}:00 | RR={RR}")

    if len(df) < EMA_PERIOD + 10:
        print(f"⚠️ Muy pocas velas para EMA{EMA_PERIOD}.")
        return

    print("\n🔍 Calculando estructura...")
    est = EstructuraMercado(df, n_velas=SWING_N)
    est.calcular_swings()
    est.detectar_bos()
    est.detectar_fvg()
    df_final = est.detectar_order_blocks(lookback=OB_LOOKBACK)

    print("\n📊 Estructura por año:")
    for col in ['bos_bullish', 'bos_bearish', 'ob_bullish', 'ob_bearish',
                'ob_bullish_fvg', 'ob_bearish_fvg']:
        s = df_final.groupby(df_final.index.year)[col].sum()
        print(f"  {col}: {dict(s)}")

    print(f"\n--- 🚀 Comparativa (RR={RR}) ---")
    resultados = {}
    for etiqueta, kwargs in CONFIGS:
        bt = Backtester(df_final.copy(), riesgo_beneficio=RR,
                        session_start_utc=SESSION_START_UTC,
                        session_end_utc=SESSION_END_UTC,
                        bar_hours=BAR_HOURS, ema_period=EMA_PERIOD,
                        **kwargs)
        res = bt.simular()
        resultados[etiqueta] = res
        reportar_metricas(res, etiqueta, RR)

    mejor = max(
        resultados,
        key=lambda k: (resultados[k]['pnl'].sum() / len(resultados[k])
                       if len(resultados[k]) > 0 else -999)
    )
    print(f"\n\n========== DIAGNÓSTICO DETALLADO: '{mejor}' ==========")
    diagnosticar_trades(resultados[mejor], mejor)

    res_mejor = resultados[mejor]
    res_year = res_mejor[res_mejor['fecha_entrada'].dt.year == SIMULATION_YEAR]
    print(f"\n=== DETALLE {SIMULATION_YEAR} — '{mejor}' ===")
    if len(res_year) == 0:
        print("Sin trades en el año objetivo.")
        return

    g = len(res_year[res_year['resultado'] == 'TP'])
    p = len(res_year[res_year['resultado'] == 'SL'])
    wr = g / len(res_year) * 100
    pnl = res_year['pnl'].sum()
    print(f"Trades: {len(res_year)} | TP: {g} | SL: {p} | WR: {wr:.2f}% | PnL: {pnl:.2f} R")
    print(res_year.tail(10))


if __name__ == "__main__":
    ejecutar_backtest()