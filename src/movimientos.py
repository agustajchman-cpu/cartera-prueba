from __future__ import annotations
import datetime as dt
import re
import shutil
import unicodedata
from pathlib import Path
import pandas as pd
import editar as ed
COMPRA = {'compre', 'compré', 'compramos', 'agregue', 'agregué', 'sume', 'sumé', 'compro', 'compra'}
VENTA = {'vendi', 'vendí', 'vendimos', 'vendo', 'venta', 'vende'}
CUENTAS = {'cta1': 'Cuenta 1', 'cuenta2': 'Cuenta 2'}
LOG_COLS = ['fecha', 'hora', 'op', 'ticker', 'cuenta', 'cantidad', 'precio', 'resultado_usd', 'respaldo', 'deshecho']

def _sin_tildes(t: str) -> str:
    return ''.join((c for c in unicodedata.normalize('NFD', t) if unicodedata.category(c) != 'Mn'))

def _num(x: str) -> float:
    x = x.replace('$', '').replace('us', '')
    if ',' in x and '.' in x:
        x = x.replace('.', '').replace(',', '.')
    else:
        x = x.replace(',', '.')
    return float(x)

def parsear(texto: str) -> dict:
    t = _sin_tildes((texto or '').strip().lower())
    if t in ('/posiciones', 'posiciones', '/alertas', 'alertas', '/deshacer', 'deshacer', '/ayuda', 'ayuda', '/start', '/estado', 'estado', '/resumen', 'resumen', '/macro', 'macro', '/semana', 'semana'):
        return {'tipo': 'comando', 'comando': t.lstrip('/')}
    cuenta = None
    for k, v in CUENTAS.items():
        if re.search(f'\\b{k}\\b', t):
            cuenta = v
            t = re.sub(f'\\b{k}\\b', ' ', t)
    t = re.sub('\\s+', ' ', t).strip()
    m = re.match('^(\\w+)\\s+(\\d+(?:[.,]\\d+)?)\\s+(?:de\\s+)?([a-z][a-z.\\-]{0,5})\\s+(?:a|@|por|en)?\\s*\\$?\\s*(?:us\\$?\\s*)?(\\d+(?:[.,]\\d+)?)$', t)
    if not m:
        return {'tipo': 'desconocido'}
    verbo = m.group(1)
    op = 'compra' if verbo in {_sin_tildes(v) for v in COMPRA} else 'venta' if verbo in {_sin_tildes(v) for v in VENTA} else None
    if op is None:
        return {'tipo': 'desconocido'}
    try:
        cant, precio = (_num(m.group(2)), _num(m.group(4)))
    except ValueError:
        return {'tipo': 'desconocido'}
    if cant <= 0 or precio <= 0:
        return {'tipo': 'desconocido'}
    return {'tipo': 'movimiento', 'op': op, 'cantidad': cant, 'ticker': m.group(3).upper(), 'precio': precio, 'cuenta': cuenta}
AYUDA = 'Escribime así:\n• compré 10 NVDA 120  (cantidad, ticker, precio por acción)\n• vendí 5 AAPL 190\n• Si el papel está en las dos cuentas o es nuevo, agregá la cuenta: compré 10 NVDA 120 Cuenta 1\n• deshacer: revierte el último movimiento\n• resumen: cómo va tu cartera hoy (también te lo mando solo, todos los días hábiles después del cierre)\n• macro: hacia dónde va la plata (miedo, tasas, dólar, refugios)\n• semana: feriados y eventos grandes de la semana (te los mando solos los domingos a la noche, y te aviso el día antes de un feriado)\n• posiciones, alertas\n• Cualquier otra cosa que escribas es una pregunta para Luis, tu analista (con IA): «¿cómo ves Micron?», «¿estoy muy concentrado?»\nOpciones todavía no.'

def _log_ruta(ruta_pos: Path) -> Path:
    return ruta_pos.parent / 'movimientos.csv'

def _leer_log(ruta_pos: Path) -> pd.DataFrame:
    p = _log_ruta(ruta_pos)
    if not p.exists():
        return pd.DataFrame(columns=LOG_COLS)
    return pd.read_csv(p, dtype=str, keep_default_na=False)

def _respaldar(ruta_pos: Path, ahora: dt.datetime) -> Path:
    d = ruta_pos.parent / 'respaldos'
    d.mkdir(exist_ok=True)
    dest = d / f'posiciones_{ahora:%Y%m%d_%H%M%S}.csv'
    n = 1
    while dest.exists():
        dest = d / f'posiciones_{ahora:%Y%m%d_%H%M%S}_{n}.csv'
        n += 1
    shutil.copy2(ruta_pos, dest)
    return dest

def _anotar(ruta_pos: Path, fila: dict) -> None:
    log = _leer_log(ruta_pos)
    log = pd.concat([log, pd.DataFrame([fila])], ignore_index=True)
    log.to_csv(_log_ruta(ruta_pos), index=False)

def aplicar(ruta_pos: Path, mov: dict, ahora: dt.datetime, info_ticker=None) -> tuple[bool, str]:
    df = ed.leer_crudo(ruta_pos)
    t, cant, precio, op = (mov['ticker'], mov['cantidad'], mov['precio'], mov['op'])
    lotes = df[df['ticker'].str.upper() == t]
    cuenta = mov.get('cuenta')
    if cuenta is None:
        cuentas = sorted(lotes['cuenta'].unique())
        if len(cuentas) == 1:
            cuenta = cuentas[0]
        elif len(cuentas) > 1:
            return (False, f"{t} está en las dos cuentas. Repetí el mensaje con la cuenta al final: «{(op[:-1] + 'é' if op == 'compra' else 'vendí')} {cant:g} {t} {precio:g} Cuenta 1» o Cuenta 2.")
        else:
            if op == 'venta':
                return (False, f'No tengo {t} en la cartera, no registré nada.')
            return (False, f'{t} es nuevo. Repetí el mensaje con la cuenta al final: «compré {cant:g} {t} {precio:g} Cuenta 1» (o Cuenta 2).')
    respaldo = _respaldar(ruta_pos, ahora)
    fecha = ahora.date()
    if op == 'compra':
        nombre, tipo = info_ticker(t) if info_ticker else (t, 'Acción')
        existente = lotes['nombre'].iloc[0] if len(lotes) else None
        ed.agregar(ruta_pos, cuenta, t, existente or nombre, lotes['tipo'].iloc[0] if len(lotes) else tipo, cant, round(cant * precio, 2), fecha)
        res, msg = (0.0, f'Registré compra: {cant:g} {t} a US$ {precio:g} en {cuenta} (total US$ {cant * precio:,.2f}).')
    else:
        propios = df[(df['ticker'].str.upper() == t) & (df['cuenta'] == cuenta)].copy()
        disponible = propios['cantidad'].astype(float).sum()
        if cant > disponible + 1e-09:
            respaldo.unlink(missing_ok=True)
            return (False, f'Tenés {disponible:g} de {t} en {cuenta} y querés vender {cant:g}. No registré nada.')
        propios['_f'] = propios['fecha_compra'].replace('', '0000-00-00')
        restante, res = (cant, 0.0)
        for idx in propios.sort_values('_f', kind='stable').index:
            if restante <= 1e-09:
                break
            c_lote = float(df.at[idx, 'cantidad'])
            toma = min(restante, c_lote)
            pc = float(df.at[idx, 'precio_compra'] or 0)
            res += toma * (precio - pc)
            nueva = c_lote - toma
            if nueva <= 1e-09:
                df = df.drop(index=idx)
            else:
                costo = float(df.at[idx, 'costo_total_usd']) * nueva / c_lote
                df.at[idx, 'cantidad'] = f'{nueva:g}'
                df.at[idx, 'costo_total_usd'] = f'{costo:.2f}'.rstrip('0').rstrip('.')
            restante -= toma
        df.reset_index(drop=True).to_csv(ruta_pos, index=False)
        signo = 'ganancia' if res >= 0 else 'pérdida'
        msg = f'Registré venta: {cant:g} {t} a US$ {precio:g} en {cuenta}. Resultado contra tu costo: {signo} de US$ {abs(res):,.2f}.'
    _anotar(ruta_pos, {'fecha': fecha.isoformat(), 'hora': f'{ahora:%H:%M}', 'op': op, 'ticker': t, 'cuenta': cuenta, 'cantidad': f'{cant:g}', 'precio': f'{precio:g}', 'resultado_usd': f'{res:.2f}', 'respaldo': respaldo.name, 'deshecho': '0'})
    return (True, msg + ' Si está mal, escribí «deshacer».')

def deshacer(ruta_pos: Path) -> tuple[bool, str]:
    log = _leer_log(ruta_pos)
    pend = log[log['deshecho'] == '0']
    if pend.empty:
        return (False, 'No hay movimientos para deshacer.')
    i = pend.index[-1]
    r = log.loc[i]
    rp = ruta_pos.parent / 'respaldos' / r['respaldo']
    if not rp.exists():
        return (False, 'No encuentro el respaldo de ese movimiento. No toqué nada.')
    shutil.copy2(rp, ruta_pos)
    log.at[i, 'deshecho'] = '1'
    log.to_csv(_log_ruta(ruta_pos), index=False)
    return (True, f"Deshice: {r['op']} de {r['cantidad']} {r['ticker']} a US$ {r['precio']} ({r['cuenta']}).")

def resumen(ruta_pos: Path) -> str:
    df = ed.leer_crudo(ruta_pos)
    df['cantidad'] = df['cantidad'].astype(float)
    g = df.groupby('ticker')['cantidad'].sum().sort_index()
    return 'Tu cartera (cantidades):\n' + '\n'.join((f'{t}: {c:g}' for t, c in g.items()))
