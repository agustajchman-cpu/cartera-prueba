import datetime as dt
from pathlib import Path
import pandas as pd
CUENTAS = ['Cuenta 1', 'Cuenta 2']
TIPOS = ['Acción', 'ETF']

def leer_crudo(ruta: Path) -> pd.DataFrame:
    return pd.read_csv(ruta, dtype=str, keep_default_na=False)

def validar_nueva(cuenta, ticker, nombre, tipo, cantidad, costo_total, fecha) -> list[str]:
    errores = []
    if cuenta not in CUENTAS:
        errores.append('Elegí una cuenta.')
    if not str(ticker or '').strip():
        errores.append('Falta el ticker.')
    if tipo not in TIPOS:
        errores.append('Elegí el tipo (Acción o ETF).')
    if not cantidad or cantidad <= 0:
        errores.append('La cantidad tiene que ser mayor que cero.')
    if not costo_total or costo_total <= 0:
        errores.append('El costo total tiene que ser mayor que cero.')
    if fecha is not None and fecha > dt.date.today():
        errores.append('La fecha de compra no puede ser futura.')
    return errores

def agregar(ruta: Path, cuenta, ticker, nombre, tipo, cantidad, costo_total, fecha=None) -> dict:
    ticker = str(ticker).strip().upper()
    precio = round(float(costo_total) / float(cantidad), 2)
    fila = {'cuenta': cuenta, 'ticker': ticker, 'nombre': (nombre or '').strip() or ticker, 'tipo': tipo, 'fecha_compra': fecha.isoformat() if fecha else '', 'cantidad': f'{float(cantidad):g}', 'costo_total_usd': f'{float(costo_total):g}', 'precio_compra': f'{precio:.2f}'}
    df = leer_crudo(ruta)
    df = pd.concat([df, pd.DataFrame([fila])], ignore_index=True)
    df.to_csv(ruta, index=False)
    return fila

def quitar(ruta: Path, indice: int) -> dict:
    df = leer_crudo(ruta)
    if not 0 <= indice < len(df):
        raise IndexError(f'No existe la fila {indice}')
    quitada = df.iloc[indice].to_dict()
    df = df.drop(index=indice).reset_index(drop=True)
    df.to_csv(ruta, index=False)
    return quitada
