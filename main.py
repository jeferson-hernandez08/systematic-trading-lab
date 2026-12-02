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

def probar_swings():
    # 1. Obtener los datos (usando la nueva función inteligente)
    df = obtener_datos()
    print(f"Datos cargados: {len(df)} velas.")
    
    # 2. Inicializar nuestra clase de estructura de mercado
    estructura = EstructuraMercado(df, n_velas=2)
    
    # 3. Calcular los swings
    df_con_swings = estructura.calcular_swings()
    
    # 4. Filtrar y mostrar solo las filas donde hubo un Swing
    swings_detectados = df_con_swings[(df_con_swings['swing_high'] == True) | (df_con_swings['swing_low'] == True)]
    
    print("\nÚltimos 10 Swings detectados en el mercado:")
    print(swings_detectados[['high', 'low', 'swing_high', 'swing_low']].tail(10))

if __name__ == "__main__":
    probar_swings()