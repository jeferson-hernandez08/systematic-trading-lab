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
        """
        Calcula los Swing Highs y Swing Lows.
        """
        # Creamos columnas vacías para guardar los swings
        self.df['swing_high'] = False
        self.df['swing_low'] = False

        # Iteramos desde la vela 'n' hasta el final (menos 'n')
        for i in range(self.n, len(self.df) - self.n):
            
            # Lógica para Swing High
            # Si el máximo actual es mayor que los 'n' máximos anteriores y posteriores
            max_izquierda = self.df['high'].iloc[i - self.n : i].max()
            max_derecha = self.df['high'].iloc[i + 1 : i + 1 + self.n].max()
            
            if self.df['high'].iloc[i] > max_izquierda and self.df['high'].iloc[i] > max_derecha:
                self.df.loc[self.df.index[i], 'swing_high'] = True

            # Lógica para Swing Low
            # Si el mínimo actual es menor que los 'n' mínimos anteriores y posteriores
            min_izquierda = self.df['low'].iloc[i - self.n : i].min()
            min_derecha = self.df['low'].iloc[i + 1 : i + 1 + self.n].min()
            
            if self.df['low'].iloc[i] < min_izquierda and self.df['low'].iloc[i] < min_derecha:
                self.df.loc[self.df.index[i], 'swing_low'] = True

        return self.df