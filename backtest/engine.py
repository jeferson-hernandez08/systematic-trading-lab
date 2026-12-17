import pandas as pd

class Backtester:
    def __init__(self, df, riesgo_beneficio=2.0):
        self.df = df
        self.rr = riesgo_beneficio
        self.trades = []
        
        # 1. FILTRO DE TENDENCIA: Calculamos la EMA de 200 periodos
        self.df['ema_200'] = self.df['close'].ewm(span=200, adjust=False).mean()

    def simular(self):
        en_operacion = False
        
        # Variables para guardar las zonas exactas de los Order Blocks
        ob_bullish_alto = None
        ob_bullish_bajo = None
        ob_bearish_alto = None
        ob_bearish_bajo = None

        # Empezamos en 200 para darle tiempo a la EMA de calcularse bien
        for i in range(200, len(self.df)):
            vela = self.df.iloc[i]
            
            # --- GESTIÓN DE OPERACIONES ABIERTAS ---
            if en_operacion:
                if self.tipo_operacion == 'BUY':
                    if vela['low'] <= self.sl:
                        self.trades.append({'fecha': self.df.index[i], 'tipo': 'BUY', 'resultado': 'SL', 'pnl': -1.0})
                        en_operacion = False
                    elif vela['high'] >= self.tp:
                        self.trades.append({'fecha': self.df.index[i], 'tipo': 'BUY', 'resultado': 'TP', 'pnl': self.rr})
                        en_operacion = False
                        
                elif self.tipo_operacion == 'SELL':
                    if vela['high'] >= self.sl:
                        self.trades.append({'fecha': self.df.index[i], 'tipo': 'SELL', 'resultado': 'SL', 'pnl': -1.0})
                        en_operacion = False
                    elif vela['low'] <= self.tp:
                        self.trades.append({'fecha': self.df.index[i], 'tipo': 'SELL', 'resultado': 'TP', 'pnl': self.rr})
                        en_operacion = False
                
                continue # Si estamos en op, pasamos a la siguiente vela

            # --- ACTUALIZACIÓN DE ZONAS DE ORDER BLOCKS ---
            # Si el radar detectó un OB, guardamos sus niveles exactos
            if vela['ob_bullish']:
                ob_bullish_alto = vela['high']
                ob_bullish_bajo = vela['low']
                
            if vela['ob_bearish']:
                ob_bearish_alto = vela['high']
                ob_bearish_bajo = vela['low']

            # --- LÓGICA DE ENTRADA ---
            tendencia_alcista = vela['close'] > vela['ema_200']
            tendencia_bajista = vela['close'] < vela['ema_200']

            # COMPRA: Tendencia alcista + Reacción en la mecha del OB alcista
            if tendencia_alcista and ob_bullish_alto is not None:
                # Si el mínimo de la vela toca el techo del OB (la mecha reacciona)
                if vela['low'] <= ob_bullish_alto and vela['close'] > ob_bullish_bajo:
                    self.tipo_operacion = 'BUY'
                    self.sl = ob_bullish_bajo * 0.999 # SL un poco debajo del OB
                    distancia_riesgo = vela['close'] - self.sl
                    self.tp = vela['close'] + (distancia_riesgo * self.rr)
                    en_operacion = True
                    
                    # Consumimos el OB (ya lo usamos para entrar)
                    ob_bullish_alto = None
                    ob_bullish_bajo = None

            # VENTA: Tendencia bajista + Reacción en la mecha del OB bajista
            elif tendencia_bajista and ob_bearish_bajo is not None:
                # Si el máximo de la vela toca el piso del OB (la mecha reacciona)
                if vela['high'] >= ob_bearish_bajo and vela['close'] < ob_bearish_alto:
                    self.tipo_operacion = 'SELL'
                    self.sl = ob_bearish_alto * 1.001 # SL un poco arriba del OB
                    distancia_riesgo = self.sl - vela['close']
                    self.tp = vela['close'] - (distancia_riesgo * self.rr)
                    en_operacion = True
                    
                    # Consumimos el OB
                    ob_bearish_alto = None
                    ob_bearish_bajo = None

        return pd.DataFrame(self.trades)