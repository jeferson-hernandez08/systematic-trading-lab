import yfinance as yf
import pandas as pd
import os
from strategies.strategy import EstructuraMercado
from backtest.engine import Backtester  # Importamos el motor de simulación

def obtener_datos():
    """Verifica si el CSV existe, si no, lo descarga y lo limpia."""
    ruta_archivo = os.path.join('data', 'EURUSD_1D.csv')
    
    # Si el archivo ya existe, lo leemos y retornamos
    if os.path.exists(ruta_archivo):
        print("✅ Archivo encontrado. Cargando datos...")
        return pd.read_csv(ruta_archivo, index_col='Date', parse_dates=True)
    
    # Si no existe, lo descargamos
    print("⚠️ Archivo no encontrado. Descargando datos por primera vez...")
    ticker = 'EURUSD=X'
    ticker_obj = yf.Ticker(ticker)
    df = ticker_obj.history(start='2015-01-01', end='2025-01-01', interval='1d')
    
    # Limpieza de datos
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
        
    df = df.rename(columns={'Open': 'open', 'High': 'high', 'Low': 'low', 'Close': 'close', 'Volume': 'volume'})
    
    # Borrar columnas innecesarias
    columnas_a_borrar = ['Adj Close', 'Dividends', 'Stock Splits']
    df = df.drop(columns=[col for col in columnas_a_borrar if col in df.columns])
    
    df.index = df.index.tz_localize(None)
    df.index = pd.to_datetime(df.index).normalize()
    df = df.dropna()
    
    # Guardar
    df.to_csv(ruta_archivo)
    print("✅ Datos descargados y guardados.")
    
    return df

def ejecutar_backtest():
    # 1. Obtener los datos
    df = obtener_datos()
    print(f"Datos cargados: {len(df)} velas.")
    
    # 2. Inicializar y calcular la estructura de mercado
    print("🔍 Calculando Swings, BOS, FVGs y Order Blocks...")
    estructura = EstructuraMercado(df, n_velas=2)
    estructura.calcular_swings()
    estructura.detectar_bos()
    estructura.detectar_fvg()
    df_final = estructura.detectar_order_blocks(lookback=15)

    # 3. Ejecutar el Backtest
    print("\n--- 🚀 INICIANDO SIMULACIÓN DE TRADING (BACKTEST) ---")
    # Configuramos un Riesgo:Beneficio de 2.0 (arriesgamos 1 para ganar 2)
    backtester = Backtester(df_final, riesgo_beneficio=2.0) 
    resultados = backtester.simular()
    # --- DIAGNÓSTICO TEMPORAL (CORREGIDO) ---
    print("\n📊 DIAGNÓSTICO POR AÑO:")

    bos_bull = df_final[df_final['bos_bullish']]
    bos_bear = df_final[df_final['bos_bearish']]
    ob_bull  = df_final[df_final['ob_bullish']]
    ob_bear  = df_final[df_final['ob_bearish']]

    print("BOS bullish por año:")
    print(bos_bull.groupby(bos_bull.index.year).size())

    print("\nBOS bearish por año:")
    print(bos_bear.groupby(bos_bear.index.year).size())

    print("\nOB bullish por año:")
    print(ob_bull.groupby(ob_bull.index.year).size())

    print("\nOB bearish por año:")
    print(ob_bear.groupby(ob_bear.index.year).size())

    if len(resultados) > 0:
        print("\nTrades por año:")
        print(resultados['fecha'].dt.year.value_counts().sort_index())
        print(f"\nRango real: {resultados['fecha'].min()} → {resultados['fecha'].max()}")
    # --- FIN DIAGNÓSTICO ---

    # 4. Mostrar Resultados y Métricas
    if len(resultados) == 0:
        print("❌ No se encontraron operaciones con estas reglas.")
    else:
        print(f"Total de operaciones simuladas: {len(resultados)}")
        
        # Contar ganadas y perdidas
        ganadas = len(resultados[resultados['resultado'] == 'TP'])
        perdidas = len(resultados[resultados['resultado'] == 'SL'])
        
        # Calcular Win Rate
        win_rate = (ganadas / len(resultados)) * 100
        
        # Calcular Profit Factor (PnL Total)
        pnl_total = resultados['pnl'].sum()
        
        print(f"✅ Ganadas (Take Profit): {ganadas}")
        print(f"❌ Perdidas (Stop Loss): {perdidas}")
        print(f"🎯 Win Rate (Porcentaje de acierto): {win_rate:.2f}%")
        print(f"💰 PnL Total (en múltiplos de riesgo 'R'): {pnl_total:.2f} R")
        
        print("\nÚltimas 10 operaciones simuladas:")
        print(resultados.tail(10))

if __name__ == "__main__":
    ejecutar_backtest()