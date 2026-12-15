import pandas as pd

class Backtester:
    def __init__(self, df, riesgo_beneficio=2.0, max_edad_ob=200):
        self.df = df
        self.rr = riesgo_beneficio
        self.trades = []
        self.max_edad_ob = max_edad_ob

        # Filtro de tendencia macro: EMA de 200
        self.df['ema_200'] = self.df['close'].ewm(span=200, adjust=False).mean()

    def simular(self):
        en_operacion = False

        # Listas de Order Blocks activos (en vez de una sola variable)
        obs_bullish = []   # [{'alto':..., 'bajo':..., 'idx':...}, ...]
        obs_bearish = []

        # Empezamos en 200 para que la EMA tenga datos
        for i in range(200, len(self.df)):
            vela = self.df.iloc[i]

            # --- 1. REGISTRAR NUEVOS ORDER BLOCKS (siempre, aunque haya trade abierto) ---
            if vela['ob_bullish']:
                obs_bullish.append({'alto': vela['high'], 'bajo': vela['low'], 'idx': i})
            if vela['ob_bearish']:
                obs_bearish.append({'alto': vela['high'], 'bajo': vela['low'], 'idx': i})

            # --- 2. LIMPIAR OBs VIEJOS O INVALIDados ---
            # Alcista: se invalida si el cierre rompe por debajo del bajo del OB
            obs_bullish = [
                ob for ob in obs_bullish
                if (i - ob['idx']) <= self.max_edad_ob and vela['close'] > ob['bajo']
            ]
            # Bajista: se invalida si el cierre rompe por encima del alto del OB
            obs_bearish = [
                ob for ob in obs_bearish
                if (i - ob['idx']) <= self.max_edad_ob and vela['close'] < ob['alto']
            ]

            # --- 3. GESTIÓN DE OPERACIÓN ABIERTA ---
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
                continue  # si estamos en op, pasamos a la siguiente vela

            # --- 4. LÓGICA DE ENTRADA ---
            tendencia_alcista = vela['close'] > vela['ema_200']
            tendencia_bajista = vela['close'] < vela['ema_200']

            # COMPRA: tendencia alcista + mecha en OB + vela de confirmación alcista
            if tendencia_alcista and obs_bullish:
                for ob in obs_bullish:
                    # La vela debe ser posterior al OB, hacer mecha en la zona
                    # y cerrar alcista (confirmación de rechazo)
                    if (ob['idx'] < i
                            and vela['low'] <= ob['alto']
                            and vela['close'] > ob['bajo']
                            and vela['close'] > vela['open']):  # ← vela alcista
                        self.tipo_operacion = 'BUY'
                        self.sl = ob['bajo'] * 0.999
                        distancia_riesgo = vela['close'] - self.sl
                        self.tp = vela['close'] + (distancia_riesgo * self.rr)
                        en_operacion = True
                        obs_bullish.remove(ob)  # consumimos SOLO este OB
                        break

            # VENTA: tendencia bajista + mecha en OB + vela de confirmación bajista
            elif tendencia_bajista and obs_bearish:
                for ob in obs_bearish:
                    if (ob['idx'] < i
                            and vela['high'] >= ob['bajo']
                            and vela['close'] < ob['alto']
                            and vela['close'] < vela['open']):  # ← vela bajista
                        self.tipo_operacion = 'SELL'
                        self.sl = ob['alto'] * 1.001
                        distancia_riesgo = self.sl - vela['close']
                        self.tp = vela['close'] - (distancia_riesgo * self.rr)
                        en_operacion = True
                        obs_bearish.remove(ob)
                        break

        return pd.DataFrame(self.trades)