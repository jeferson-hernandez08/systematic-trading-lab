import yfinance as yf
import pandas as pd
import os
from strategies.strategy import EstructuraMercado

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

def probar_estructura():
    # 1. Obtener los datos
    df = obtener_datos()
    print(f"Datos cargados: {len(df)} velas.")
    
    # 2. Inicializar nuestra clase de estructura de mercado
    estructura = EstructuraMercado(df, n_velas=2)
    
    # 3. Calcular los swings PRIMERO (porque el BOS depende de ellos)
    estructura.calcular_swings()
    
    # 4. Calcular el BOS
    df_con_bos = estructura.detectar_bos()
    
    # 5. Calcular los FVG (Fair Value Gaps)
    estructura.detectar_fvg()

    # 6. Calcular los Order Block
    df_final = estructura.detectar_order_blocks(lookback=15)

   # --- MOSTRAR RESULTADOS ---
    
    # Filtro para BOS
    bos_detectados = df_final[(df_final['bos_bullish'] == True) | (df_final['bos_bearish'] == True)]
    print("\nÚltimos 10 BOS (Break of Structure) detectados en el mercado:")
    print(bos_detectados[['close', 'bos_bullish', 'bos_bearish']].tail(10))

    # Filtro para FVG
    fvgs_detectados = df_final[(df_final['fvg_bullish'] == True) | (df_final['fvg_bearish'] == True)]
    print("\nÚltimos 10 Fair Value Gaps (FVG) detectados en el mercado:")
    print(fvgs_detectados[['close', 'fvg_bullish', 'fvg_bearish']].tail(10))

    # Filtro para Order Blocks
    obs_detectados = df_final[(df_final['ob_bullish'] == True) | (df_final['ob_bearish'] == True)]
    print("\nÚltimos 10 Order Blocks (OB) detectados en el mercado:")
    print(obs_detectados[['open', 'close', 'ob_bullish', 'ob_bearish']].tail(10))

if __name__ == "__main__":
    probar_estructura()