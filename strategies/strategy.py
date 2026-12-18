import pandas as pd


class EstructuraMercado:
    def __init__(self, df, n_velas=2):
        self.df = df
        self.n = n_velas

    def calcular_swings(self):
        """Swing highs/lows con n velas a izquierda y derecha."""
        self.df['swing_high'] = False
        self.df['swing_low'] = False

        for i in range(self.n, len(self.df) - self.n):
            max_izq = self.df['high'].iloc[i - self.n : i].max()
            max_der = self.df['high'].iloc[i + 1 : i + 1 + self.n].max()
            if self.df['high'].iloc[i] > max_izq and self.df['high'].iloc[i] > max_der:
                self.df.loc[self.df.index[i], 'swing_high'] = True

            min_izq = self.df['low'].iloc[i - self.n : i].min()
            min_der = self.df['low'].iloc[i + 1 : i + 1 + self.n].min()
            if self.df['low'].iloc[i] < min_izq and self.df['low'].iloc[i] < min_der:
                self.df.loc[self.df.index[i], 'swing_low'] = True

        return self.df

    def detectar_bos(self):
        """BOS causal: swing confirmado tras n velas."""
        self.df['bos_bullish'] = False
        self.df['bos_bearish'] = False

        ultimo_swing_high = None
        ultimo_swing_low = None

        for i in range(len(self.df)):
            confirm_idx = i - self.n
            if confirm_idx >= 0:
                if self.df['swing_high'].iloc[confirm_idx]:
                    ultimo_swing_high = self.df['high'].iloc[confirm_idx]
                if self.df['swing_low'].iloc[confirm_idx]:
                    ultimo_swing_low = self.df['low'].iloc[confirm_idx]

            cierre = self.df['close'].iloc[i]

            if ultimo_swing_high is not None and cierre > ultimo_swing_high:
                self.df.loc[self.df.index[i], 'bos_bullish'] = True
                ultimo_swing_high = None

            if ultimo_swing_low is not None and cierre < ultimo_swing_low:
                self.df.loc[self.df.index[i], 'bos_bearish'] = True
                ultimo_swing_low = None

        return self.df

    def detectar_fvg(self):
        """FVG (3 velas) + guarda la zona (low/high) para usarla como confluencia."""
        self.df['fvg_bullish'] = False
        self.df['fvg_bearish'] = False
        self.df['fvg_bullish_low'] = float('nan')
        self.df['fvg_bullish_high'] = float('nan')
        self.df['fvg_bearish_low'] = float('nan')
        self.df['fvg_bearish_high'] = float('nan')

        for i in range(2, len(self.df)):
            if self.df['low'].iloc[i] > self.df['high'].iloc[i - 2]:
                self.df.loc[self.df.index[i], 'fvg_bullish'] = True
                self.df.loc[self.df.index[i], 'fvg_bullish_low'] = self.df['high'].iloc[i - 2]
                self.df.loc[self.df.index[i], 'fvg_bullish_high'] = self.df['low'].iloc[i]

            if self.df['high'].iloc[i] < self.df['low'].iloc[i - 2]:
                self.df.loc[self.df.index[i], 'fvg_bearish'] = True
                self.df.loc[self.df.index[i], 'fvg_bearish_low'] = self.df['low'].iloc[i - 2]
                self.df.loc[self.df.index[i], 'fvg_bearish_high'] = self.df['high'].iloc[i]

        return self.df

    def detectar_order_blocks(self, lookback=15):
        """
        OB = última vela de contra-tendencia antes del BOS.
        Guarda también:
          - ob_*_bos_idx: posición del BOS que lo valida (activación causal)
          - ob_*_fvg: True si hay un FVG del mismo signo que solapa la zona OB
                      entre la vela del OB y la del BOS.
        """
        self.df['ob_bullish'] = False
        self.df['ob_bearish'] = False
        self.df['ob_bullish_bos_idx'] = -1
        self.df['ob_bearish_bos_idx'] = -1
        self.df['ob_bullish_fvg'] = False
        self.df['ob_bearish_fvg'] = False

        for i in range(1, len(self.df)):
            if self.df['bos_bullish'].iloc[i]:
                for j in range(i - 1, max(0, i - lookback - 1), -1):
                    if self.df['close'].iloc[j] < self.df['open'].iloc[j]:
                        self.df.loc[self.df.index[j], 'ob_bullish'] = True
                        self.df.loc[self.df.index[j], 'ob_bullish_bos_idx'] = int(i)

                        ob_lo = self.df['low'].iloc[j]
                        ob_hi = self.df['high'].iloc[j]
                        fvg_ok = False
                        for k in range(max(2, j - 2), i + 1):
                            if self.df['fvg_bullish'].iloc[k]:
                                f_lo = self.df['fvg_bullish_low'].iloc[k]
                                f_hi = self.df['fvg_bullish_high'].iloc[k]
                                if f_lo < ob_hi and f_hi > ob_lo:
                                    fvg_ok = True
                                    break
                        self.df.loc[self.df.index[j], 'ob_bullish_fvg'] = fvg_ok
                        break

            if self.df['bos_bearish'].iloc[i]:
                for j in range(i - 1, max(0, i - lookback - 1), -1):
                    if self.df['close'].iloc[j] > self.df['open'].iloc[j]:
                        self.df.loc[self.df.index[j], 'ob_bearish'] = True
                        self.df.loc[self.df.index[j], 'ob_bearish_bos_idx'] = int(i)

                        ob_lo = self.df['low'].iloc[j]
                        ob_hi = self.df['high'].iloc[j]
                        fvg_ok = False
                        for k in range(max(2, j - 2), i + 1):
                            if self.df['fvg_bearish'].iloc[k]:
                                f_lo = self.df['fvg_bearish_low'].iloc[k]
                                f_hi = self.df['fvg_bearish_high'].iloc[k]
                                if f_lo < ob_hi and f_hi > ob_lo:
                                    fvg_ok = True
                                    break
                        self.df.loc[self.df.index[j], 'ob_bearish_fvg'] = fvg_ok
                        break

        return self.df