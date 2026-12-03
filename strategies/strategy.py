import pandas as pd

class EstructuraMercado:
    def __init__(self, df, n_velas=2):
        """
        df: El DataFrame con los datos (open, high, low, close).
        n_velas: Cuántas velas a la izquierda y derecha miramos para confirmar un swing.
        """
        self.df = df
        self.n = n_velas

    def calcular_swings(self):
        """Calcula los Swing Highs y Swing Lows."""
        self.df['swing_high'] = False
        self.df['swing_low'] = False

        for i in range(self.n, len(self.df) - self.n):
            # Lógica para Swing High
            max_izquierda = self.df['high'].iloc[i - self.n : i].max()
            max_derecha = self.df['high'].iloc[i + 1 : i + 1 + self.n].max()
            if self.df['high'].iloc[i] > max_izquierda and self.df['high'].iloc[i] > max_derecha:
                self.df.loc[self.df.index[i], 'swing_high'] = True

            # Lógica para Swing Low
            min_izquierda = self.df['low'].iloc[i - self.n : i].min()
            min_derecha = self.df['low'].iloc[i + 1 : i + 1 + self.n].min()
            if self.df['low'].iloc[i] < min_izquierda and self.df['low'].iloc[i] < min_derecha:
                self.df.loc[self.df.index[i], 'swing_low'] = True
                
        return self.df

    def detectar_bos(self):
        """Detecta las rupturas de estructura (BOS) basándose en el cierre de la vela."""
        self.df['bos_bullish'] = False
        self.df['bos_bearish'] = False

        ultimo_swing_high = None
        ultimo_swing_low = None

        for i in range(len(self.df)):
            # 1. Actualizamos los últimos swings conocidos
            if self.df['swing_high'].iloc[i]:
                ultimo_swing_high = self.df['high'].iloc[i]
            if self.df['swing_low'].iloc[i]:
                ultimo_swing_low = self.df['low'].iloc[i]

            cierre_actual = self.df['close'].iloc[i]

            # 2. BOS Alcista (Rompemos el último Swing High)
            if ultimo_swing_high is not None and cierre_actual > ultimo_swing_high:
                self.df.loc[self.df.index[i], 'bos_bullish'] = True
                ultimo_swing_high = None # Lo reiniciamos para no marcar la misma ruptura varias veces

            # 3. BOS Bajista (Rompemos el último Swing Low)
            if ultimo_swing_low is not None and cierre_actual < ultimo_swing_low:
                self.df.loc[self.df.index[i], 'bos_bearish'] = True
                ultimo_swing_low = None # Lo reiniciamos

        return self.df

    
    def detectar_fvg(self):
        """
        Detecta Fair Value Gaps (FVG) usando el patrón de 3 velas.
        """
        self.df['fvg_bullish'] = False
        self.df['fvg_bearish'] = False

        # Empezamos desde la vela 3 (índice 2)
        for i in range(2, len(self.df)):
            # --- FVG ALCISTA ---
            # Si el mínimo de la vela actual (3) es mayor que el máximo de la vela 1 (i-2)
            if self.df['low'].iloc[i] > self.df['high'].iloc[i-2]:
                self.df.loc[self.df.index[i], 'fvg_bullish'] = True
            
            # --- FVG BAJISTA ---
            # Si el máximo de la vela actual (3) es menor que el mínimo de la vela 1 (i-2)
            if self.df['high'].iloc[i] < self.df['low'].iloc[i-2]:
                self.df.loc[self.df.index[i], 'fvg_bearish'] = True

        return self.df

    def detectar_order_blocks(self, lookback=3):
        """
        Detecta Order Blocks buscando la última vela de contra-tendencia 
        antes de un BOS.
        """
        self.df['ob_bullish'] = False
        self.df['ob_bearish'] = False

        for i in range(1, len(self.df)):
            # Si hay un BOS alcista en la vela actual
            if self.df['bos_bullish'].iloc[i]:
                # Miramos hacia atrás (hasta 'lookback' velas) buscando la última vela bajista
                for j in range(i-1, max(0, i-lookback-1), -1):
                    if self.df['close'].iloc[j] < self.df['open'].iloc[j]: # Si es bajista
                        self.df.loc[self.df.index[j], 'ob_bullish'] = True
                        break # Ya la encontramos, dejamos de buscar

            # Si hay un BOS bajista en la vela actual
            if self.df['bos_bearish'].iloc[i]:
                # Miramos hacia atrás buscando la última vela alcista
                for j in range(i-1, max(0, i-lookback-1), -1):
                    if self.df['close'].iloc[j] > self.df['open'].iloc[j]: # Si es alcista
                        self.df.loc[self.df.index[j], 'ob_bearish'] = True
                        break # Ya la encontramos

        return self.df