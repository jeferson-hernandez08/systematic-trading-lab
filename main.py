import yfinance as yf
import pandas as pd
import os

# 1. Crear la carpeta data si no existe
if not os.path.exists('data'):
    os.makedirs('data')

# 2. Descargar datos (EUR/USD en temporalidad de 1 hora)
# yfinance usa el ticker 'EURUSD=X'
print("Descargando datos históricos...")
df = yf.download('EURUSD=X', start='2020-01-01', end='2023-12-31', interval='1h')

# 3. Limpiar los datos (yfinance a veces trae columnas con MultIndex)
if isinstance(df.columns, pd.MultiIndex):
    df.columns = df.columns.get_level_values(0)

# Renombrar columnas al estándar de Python para trading
df.rename(columns={'Open': 'open', 'High': 'high', 'Low': 'low', 'Close': 'close', 'Volume': 'volume'}, inplace=True)

# Asegurarnos de que el índice sea datetime
df.index = pd.to_datetime(df.index)

# 4. Guardar en un CSV dentro de la carpeta data
ruta_archivo = 'data/EURUSD_1H.csv'
df.to_csv(ruta_archivo)
print(f"Datos guardados exitosamente en {ruta_archivo}")

# Mostrar las primeras 5 filas para verificar
print(df.head())