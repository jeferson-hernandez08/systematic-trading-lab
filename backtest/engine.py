import pandas as pd


class Backtester:
    def __init__(self, df, riesgo_beneficio=2.0,
                 session_start_utc=None, session_end_utc=None,
                 bar_hours=4, ema_period=200,
                 confirmacion_entrada='touch', fvg_filter=False,
                 sl_mode='ob_base',
                 ema_gap_min=0.0,
                 daily_bias_filter=False):
        self.df = df
        self.rr = riesgo_beneficio
        self.trades = []
        self.session_start_utc = session_start_utc
        self.session_end_utc = session_end_utc
        self.bar_hours = bar_hours
        self.confirmacion_entrada = confirmacion_entrada
        self.fvg_filter = fvg_filter
        self.sl_mode = sl_mode
        self.ema_gap_min = ema_gap_min
        self.daily_bias_filter = daily_bias_filter

        self.df['ema_200'] = self.df['close'].ewm(span=ema_period, adjust=False).mean()

        if daily_bias_filter:
            daily_close = self.df['close'].resample('1D').last().dropna()
            daily_ema = daily_close.ewm(span=ema_period, adjust=False).mean()
            daily_ema_prev = daily_ema.shift(1)  # día previo cerrado = causal
            mapped = daily_ema_prev.reindex(self.df.index.normalize()).values
            self.df['daily_ema'] = mapped

    def _in_session(self, ts):
        if self.session_start_utc is None or self.session_end_utc is None:
            return True
        hour = ts.hour + ts.minute / 60.0
        if self.session_start_utc <= self.session_end_utc:
            return self.session_start_utc <= hour < self.session_end_utc
        return hour >= self.session_start_utc or hour < self.session_end_utc

    def _bullish_entry_ok(self, vela, prev, ob_alto, ob_bajo):
        if self.confirmacion_entrada == 'touch':
            return vela['low'] <= ob_alto and vela['close'] > ob_bajo
        if self.confirmacion_entrada == 'close_above':
            return vela['low'] <= ob_alto and vela['close'] > ob_alto
        return False

    def _bearish_entry_ok(self, vela, prev, ob_alto, ob_bajo):
        if self.confirmacion_entrada == 'touch':
            return vela['high'] >= ob_bajo and vela['close'] < ob_alto
        if self.confirmacion_entrada == 'close_above':
            return vela['high'] >= ob_bajo and vela['close'] < ob_bajo
        return False

    def _compute_sl(self, vela, ob_bajo_o_alto, direction):
        if self.sl_mode == 'ob_base':
            # Baseline: buffer 0.1% debajo/encima del base del OB
            if direction == 'BUY':
                return ob_bajo_o_alto * 0.999
            return ob_bajo_o_alto * 1.001
        if self.sl_mode == 'bar_extreme':
            # Tighter: buffer 0.05% debajo/encima del extremo de la vela de entrada
            if direction == 'BUY':
                return vela['low'] * 0.9995
            return vela['high'] * 1.0005
        raise ValueError(f"sl_mode desconocido: {self.sl_mode}")

    def _close_trade(self, resultado, pnl, idx_salida):
        self.trades.append({
            'fecha_entrada': self.df.index[self.entry_idx],
            'fecha_salida': self.df.index[idx_salida],
            'tipo': self.tipo_operacion,
            'resultado': resultado,
            'pnl': pnl,
            'entry': self.entry_price,
            'sl': self.sl,
            'tp': self.tp,
        })

    def simular(self):
        en_operacion = False
        ob_bull_alto = ob_bull_bajo = ob_bull_act = None
        ob_bull_fvg = False
        ob_bear_alto = ob_bear_bajo = ob_bear_act = None
        ob_bear_fvg = False

        for i in range(200, len(self.df)):
            vela = self.df.iloc[i]
            prev = self.df.iloc[i - 1] if i > 0 else None

            # --- Gestión de operación abierta ---
            if en_operacion:
                if self.tipo_operacion == 'BUY':
                    if vela['low'] <= self.sl:
                        self._close_trade('SL', -1.0, i)
                        en_operacion = False
                    elif vela['high'] >= self.tp:
                        self._close_trade('TP', self.rr, i)
                        en_operacion = False
                elif self.tipo_operacion == 'SELL':
                    if vela['high'] >= self.sl:
                        self._close_trade('SL', -1.0, i)
                        en_operacion = False
                    elif vela['low'] <= self.tp:
                        self._close_trade('TP', self.rr, i)
                        en_operacion = False
                continue

            # --- Actualizar zonas OB ---
            if vela['ob_bullish']:
                ob_bull_alto = vela['high']
                ob_bull_bajo = vela['low']
                ob_bull_act = int(vela['ob_bullish_bos_idx'])
                ob_bull_fvg = bool(vela.get('ob_bullish_fvg', False))

            if vela['ob_bearish']:
                ob_bear_alto = vela['high']
                ob_bear_bajo = vela['low']
                ob_bear_act = int(vela['ob_bearish_bos_idx'])
                ob_bear_fvg = bool(vela.get('ob_bearish_fvg', False))

            # --- Filtro de sesión ---
            bar_close = self.df.index[i] + pd.Timedelta(hours=self.bar_hours)
            if not self._in_session(bar_close):
                continue

            # --- Filtro de "choppiness" (distancia a EMA200) ---
            if self.ema_gap_min > 0:
                gap = abs(vela['close'] - vela['ema_200']) / vela['ema_200']
                if gap < self.ema_gap_min:
                    continue

            tend_alc = vela['close'] > vela['ema_200']
            tend_baj = vela['close'] < vela['ema_200']

            # --- Filtro de sesgo diario ---
            if self.daily_bias_filter:
                if tend_alc and vela['close'] <= vela['daily_ema']:
                    tend_alc = False
                if tend_baj and vela['close'] >= vela['daily_ema']:
                    tend_baj = False

            # --- BUY ---
            if (tend_alc and ob_bull_alto is not None
                    and ob_bull_act is not None and i > ob_bull_act):
                fvg_ok = (not self.fvg_filter) or ob_bull_fvg
                if fvg_ok and self._bullish_entry_ok(vela, prev, ob_bull_alto, ob_bull_bajo):
                    self.tipo_operacion = 'BUY'
                    self.entry_price = vela['close']
                    self.sl = self._compute_sl(vela, ob_bull_bajo, 'BUY')
                    dist = self.entry_price - self.sl
                    self.tp = self.entry_price + dist * self.rr
                    self.entry_idx = i
                    en_operacion = True
                    ob_bull_alto = ob_bull_bajo = ob_bull_act = None
                    ob_bull_fvg = False

            # --- SELL ---
            elif (tend_baj and ob_bear_bajo is not None
                  and ob_bear_act is not None and i > ob_bear_act):
                fvg_ok = (not self.fvg_filter) or ob_bear_fvg
                if fvg_ok and self._bearish_entry_ok(vela, prev, ob_bear_alto, ob_bear_bajo):
                    self.tipo_operacion = 'SELL'
                    self.entry_price = vela['close']
                    self.sl = self._compute_sl(vela, ob_bear_alto, 'SELL')
                    dist = self.sl - self.entry_price
                    self.tp = self.entry_price - dist * self.rr
                    self.entry_idx = i
                    en_operacion = True
                    ob_bear_alto = ob_bear_bajo = ob_bear_act = None
                    ob_bear_fvg = False

        return pd.DataFrame(self.trades)