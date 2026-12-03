import pandas as pd

class Backtester:
    def __init__(self, df, riesgo_beneficio=2.0):
        self.df = df
        self.rr = riesgo_beneficio
        self.trades = []

    def simular(self):
        """
        Simula las operaciones vela por vela.
        """
        en_operacion = False
        
        for i in range(20, len(self.df)): # Empezamos en 20 para tener historia
            if en_operacion:
                # Si ya estamos en una operación, revisamos si tocó SL o TP en la vela actual
                vela = self.df.iloc[i]
                
                if self.tipo_operacion == 'BUY':
                    # Revisamos si el mínimo tocó el Stop Loss
                    if vela['low'] <= self.sl:
                        self.trades.append({'fecha': self.df.index[i], 'tipo': 'BUY', 'resultado': 'SL', 'pnl': -1.0})
                        en_operacion = False
                    # Revisamos si el máximo tocó el Take Profit
                    elif vela['high'] >= self.tp:
                        self.trades.append({'fecha': self.df.index[i], 'tipo': 'BUY', 'resultado': 'TP', 'pnl': self.rr})
                        en_operacion = False
                        
                elif self.tipo_operacion == 'SELL':
                    # Revisamos si el máximo tocó el Stop Loss
                    if vela['high'] >= self.sl:
                        self.trades.append({'fecha': self.df.index[i], 'tipo': 'SELL', 'resultado': 'SL', 'pnl': -1.0})
                        en_operacion = False
                    # Revisamos si el mínimo tocó el Take Profit
                    elif vela['low'] <= self.tp:
                        self.trades.append({'fecha': self.df.index[i], 'tipo': 'SELL', 'resultado': 'TP', 'pnl': self.rr})
                        en_operacion = False
                
                continue # Si estamos en operación, pasamos a la siguiente vela

            # Si no estamos en operación, buscamos señales de entrada
            vela_actual = self.df.iloc[i]
            
            # --- LÓGICA DE COMPRA (BULLISH) ---
            # 1. Si hubo un BOS alcista reciente (en las últimas 5 velas)
            bos_reciente = self.df['bos_bullish'].iloc[i-5:i].any()
            
            # 2. Si la vela actual toca un FVG alcista o un OB alcista
            toca_fvg = vela_actual['low'] <= self.df['high'].iloc[i-1] # Simplificación: toca la zona del FVG
            toca_ob = vela_actual['low'] <= self.df['high'].iloc[i-1] # Simplificación: toca la zona del OB
            
            if bos_reciente and (toca_fvg or toca_ob):
                self.tipo_operacion = 'BUY'
                self.sl = vela_actual['low'] * 0.999 # SL un poquito debajo del mínimo actual
                distancia_riesgo = vela_actual['close'] - self.sl
                self.tp = vela_actual['close'] + (distancia_riesgo * self.rr) # TP usando el R:R
                en_operacion = True

            # --- LÓGICA DE VENTA (BEARISH) ---
            # 1. Si hubo un BOS bajista reciente
            bos_bajista_reciente = self.df['bos_bearish'].iloc[i-5:i].any()
            
            if bos_bajista_reciente and (toca_fvg or toca_ob):
                self.tipo_operacion = 'SELL'
                self.sl = vela_actual['high'] * 1.001 # SL un poquito arriba del máximo actual
                distancia_riesgo = self.sl - vela_actual['close']
                self.tp = vela_actual['close'] - (distancia_riesgo * self.rr)
                en_operacion = True

        return pd.DataFrame(self.trades)