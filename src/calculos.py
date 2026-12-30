from __future__ import annotations
import datetime as dt
import pandas as pd
COLUMNAS = ['cuenta', 'ticker', 'nombre', 'tipo', 'fecha_compra', 'cantidad', 'costo_total_usd', 'precio_compra']

def cargar_posiciones(ruta) -> pd.DataFrame:
    df = pd.read_csv(ruta, dtype={'fecha_compra': 'string'})
    faltan = [c for c in COLUMNAS if c not in df.columns]
    if faltan:
        raise ValueError(f'Faltan columnas en posiciones.csv: {faltan}')
    df['ticker'] = df['ticker'].str.strip().str.upper()
    df['fecha_compra'] = pd.to_datetime(df['fecha_compra'], errors='coerce')
    for c in ('cantidad', 'costo_total_usd', 'precio_compra'):
        df[c] = pd.to_numeric(df[c], errors='raise')
    return df

def con_precios(df: pd.DataFrame, precios: dict, hoy: dt.date | None=None) -> pd.DataFrame:
    out = df.copy()
    hoy = hoy or dt.date.today()
    out['precio_actual'] = out['ticker'].map(lambda t: precios.get(t, {}).get('price'))
    out['precio_previo'] = out['ticker'].map(lambda t: precios.get(t, {}).get('prev'))
    out['var_dia_pct'] = (out['precio_actual'] / out['precio_previo'] - 1) * 100
    out['valor'] = out['cantidad'] * out['precio_actual']
    out['resultado_usd'] = out['valor'] - out['costo_total_usd']
    out['resultado_pct'] = (out['valor'] / out['costo_total_usd'] - 1) * 100
    total = out['valor'].sum()
    out['peso_pct'] = out['valor'] / total * 100 if total else float('nan')
    out['dias'] = out['fecha_compra'].map(lambda d: (hoy - d.date()).days if pd.notna(d) else None)
    return out

def totales(df: pd.DataFrame) -> dict:
    valor = float(df['valor'].sum())
    costo = float(df['costo_total_usd'].sum())
    valor_ayer = float((df['valor'] / (1 + df['var_dia_pct'] / 100)).sum())
    return {'valor': valor, 'costo': costo, 'resultado_usd': valor - costo, 'resultado_pct': (valor / costo - 1) * 100 if costo else float('nan'), 'dia_usd': valor - valor_ayer, 'dia_pct': (valor / valor_ayer - 1) * 100 if valor_ayer else float('nan'), 'ganan': int((df['resultado_usd'] > 0).sum()), 'pierden': int((df['resultado_usd'] < 0).sum())}

def consolidar(df: pd.DataFrame, ticker: str) -> dict:
    r = df[df['ticker'] == ticker]
    q = float(r['cantidad'].sum())
    costo = float(r['costo_total_usd'].sum())
    valor = float(r['valor'].sum())
    fechas = r['fecha_compra'].dropna()
    return {'ticker': ticker, 'nombre': r['nombre'].iloc[0], 'tipo': r['tipo'].iloc[0], 'cuentas': ' + '.join(sorted(r['cuenta'].unique())), 'cantidad': q, 'costo': costo, 'precio_promedio': costo / q, 'valor': valor, 'resultado_usd': valor - costo, 'resultado_pct': (valor / costo - 1) * 100, 'peso_pct': float(r['peso_pct'].sum()), 'fecha': fechas.min().date() if len(fechas) else None, 'posiciones': len(r), 'con_fecha': int(len(fechas))}

def concentracion(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby('ticker', as_index=False)['valor'].sum().sort_values('valor', ascending=False)
    g['peso_pct'] = g['valor'] / g['valor'].sum() * 100
    g['acumulado_pct'] = g['peso_pct'].cumsum()
    return g.reset_index(drop=True)
