import pandas as pd


class Backtester:
    def __init__(self, df, riesgo_beneficio=2.0,
                 session_start_utc=None, session_end_utc=None,
                 bar_hours=4, ema_period=200):
        """
        df: DataFrame con features (swing_*, bos_*, ob_*, ob_*_bos_idx).
        session_start_utc / session_end_utc: horas UTC (float o int).
            Ej.: 12 y 18 => entradas solo con close de vela entre 12:00 y 18:00 UTC.
        bar_hours: duración de la vela (4 para 4H). Se usa para calcular el close.
        """
        self.df = df
        self.rr = riesgo_beneficio
        self.trades = []
        self.session_start_utc = session_start_utc
        self.session_end_utc = session_end_utc
        self.bar_hours = bar_hours

        self.df['ema_200'] = self.df['close'].ewm(span=ema_period, adjust=False).mean()

    def _in_session(self, timestamp):
        """True si la hora del timestamp (UTC) cae en la sesión configurada."""
        if self.session_start_utc is None or self.session_end_utc is None:
            return True
        hour = timestamp.hour + timestamp.minute / 60.0
        if self.session_start_utc <= self.session_end_utc:
            return self.session_start_utc <= hour < self.session_end_utc
        return hour >= self.session_start_utc or hour < self.session_end_utc

    def simular(self):
        en_operacion = False

        ob_bullish_alto = None
        ob_bullish_bajo = None
        ob_bullish_activacion = None

        ob_bearish_alto = None
        ob_bearish_bajo = None
        ob_bearish_activacion = None

        for i in range(200, len(self.df)):
            vela = self.df.iloc[i]

            # --- Gestión de operación abierta ---
            if en_operacion:
                if self.tipo_operacion == 'BUY':
                    if vela['low'] <= self.sl:
                        self.trades.append({'fecha': self.df.index[i], 'tipo': 'BUY',
                                            'resultado': 'SL', 'pnl': -1.0})
                        en_operacion = False
                    elif vela['high'] >= self.tp:
                        self.trades.append({'fecha': self.df.index[i], 'tipo': 'BUY',
                                            'resultado': 'TP', 'pnl': self.rr})
                        en_operacion = False
                elif self.tipo_operacion == 'SELL':
                    if vela['high'] >= self.sl:
                        self.trades.append({'fecha': self.df.index[i], 'tipo': 'SELL',
                                            'resultado': 'SL', 'pnl': -1.0})
                        en_operacion = False
                    elif vela['low'] <= self.tp:
                        self.trades.append({'fecha': self.df.index[i], 'tipo': 'SELL',
                                            'resultado': 'TP', 'pnl': self.rr})
                        en_operacion = False
                continue

            # --- Actualización de zonas OB (siempre, incluso fuera de sesión) ---
            if vela['ob_bullish']:
                ob_bullish_alto = vela['high']
                ob_bullish_bajo = vela['low']
                ob_bullish_activacion = int(vela['ob_bullish_bos_idx'])

            if vela['ob_bearish']:
                ob_bearish_alto = vela['high']
                ob_bearish_bajo = vela['low']
                ob_bearish_activacion = int(vela['ob_bearish_bos_idx'])

            # --- Filtro de sesión (solo para entradas) ---
            bar_close_time = self.df.index[i] + pd.Timedelta(hours=self.bar_hours)
            if not self._in_session(bar_close_time):
                continue

            # --- Tendencia ---
            tendencia_alcista = vela['close'] > vela['ema_200']
            tendencia_bajista = vela['close'] < vela['ema_200']

            # --- Entrada BUY: OB alcista activo + retesteo + tendencia ---
            if (tendencia_alcista
                    and ob_bullish_alto is not None
                    and ob_bullish_activacion is not None
                    and i > ob_bullish_activacion):
                if vela['low'] <= ob_bullish_alto and vela['close'] > ob_bullish_bajo:
                    self.tipo_operacion = 'BUY'
                    self.sl = ob_bullish_bajo * 0.999
                    dist = vela['close'] - self.sl
                    self.tp = vela['close'] + dist * self.rr
                    en_operacion = True
                    ob_bullish_alto = None
                    ob_bullish_bajo = None
                    ob_bullish_activacion = None

            # --- Entrada SELL ---
            elif (tendencia_bajista
                  and ob_bearish_bajo is not None
                  and ob_bearish_activacion is not None
                  and i > ob_bearish_activacion):
                if vela['high'] >= ob_bearish_bajo and vela['close'] < ob_bearish_alto:
                    self.tipo_operacion = 'SELL'
                    self.sl = ob_bearish_alto * 1.001
                    dist = self.sl - vela['close']
                    self.tp = vela['close'] - dist * self.rr
                    en_operacion = True
                    ob_bearish_alto = None
                    ob_bearish_bajo = None
                    ob_bearish_activacion = None

        return pd.DataFrame(self.trades)