from __future__ import annotations
import csv
import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd
DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']
FERIADOS_ES = {'Thanksgiving': 'Acción de Gracias', 'Christmas': 'Navidad', "New Year's Day": 'Año Nuevo', 'Martin Luther King Jr. Day': 'Día de Martin Luther King', "Washington's Birthday": 'Día de los Presidentes', 'Good Friday': 'Viernes Santo', 'Memorial Day': 'Día de los Caídos', 'Juneteenth': 'Juneteenth', 'Independence Day': 'Día de la Independencia (4 de julio)', 'Labor Day': 'Día del Trabajo'}
IMPACTO = {'empleo': 'Muestra si se crean muchos o pocos trabajos. Un dato muy fuerte suele hacer pensar que las tasas seguirán altas (malo para acciones de crecimiento); uno muy flojo despierta miedo a recesión. Los datos extremos mueven el mercado.', 'inflacion': 'Mide cuánto subieron los precios. Si sale más alta de lo esperado, suben las tasas esperadas y suelen caer las acciones y los bonos; si sale más baja, al revés.', 'tasas': 'La Reserva Federal decide la tasa de interés de EE.UU. Importa tanto lo que decide como el tono del comunicado y las proyecciones: puede mover bonos, dólar y acciones.', 'opciones': 'Vencen muchos contratos de opciones a la vez. Suele haber más volumen y movimientos bruscos al cierre, sin una noticia detrás.', 'resultados': 'La empresa publica sus números del trimestre. Es el día de más movimiento de esa acción.'}
_cal = None

def cal():
    global _cal
    if _cal is None:
        import exchange_calendars as xc
        _cal = xc.get_calendar('XNYS')
    return _cal

def fmt(f: dt.date) -> str:
    return f'{DIAS[f.weekday()]} {f.day}/{f.month}'

def lunes_de(f: dt.date) -> dt.date:
    return f - dt.timedelta(days=f.weekday())

def _motivo_cierre(f: dt.date) -> str:
    try:
        h = cal().regular_holidays.holidays(start=pd.Timestamp(f), end=pd.Timestamp(f), return_name=True)
        if len(h):
            n = str(h.iloc[0])
            return FERIADOS_ES.get(n, n)
    except Exception:
        pass
    return 'feriado especial'

def _motivo_media(f: dt.date) -> str:
    if f.month == 11:
        return 'día después de Acción de Gracias'
    if f.month == 12 and f.day == 24:
        return 'Nochebuena'
    if f.month == 7 and f.day == 3:
        return 'víspera del 4 de julio'
    return 'cierre anticipado'

def dia(f: dt.date) -> dict:
    d = {'fecha': f, 'estado': 'abre', 'cierre': '16:00', 'motivo': ''}
    if f.weekday() >= 5:
        d.update(estado='fin de semana', cierre='')
        return d
    try:
        c = cal()
        ts = pd.Timestamp(f)
        if not c.is_session(ts):
            d.update(estado='cerrado', cierre='', motivo=_motivo_cierre(f))
            return d
        hh = c.session_close(ts).tz_convert('America/New_York').strftime('%H:%M')
    except Exception:
        d.update(estado='sin datos', cierre='')
        return d
    d['cierre'] = hh
    if hh != '16:00':
        d.update(estado='media', motivo=_motivo_media(f))
    return d

def semana(lunes: dt.date) -> list[dict]:
    return [dia(lunes + dt.timedelta(days=i)) for i in range(5)]

def vencimiento_opciones(anio: int, mes: int) -> dt.date:
    d = dt.date(anio, mes, 1)
    d += dt.timedelta(days=(4 - d.weekday()) % 7 + 14)
    while dia(d)['estado'] in ('cerrado', 'fin de semana'):
        d -= dt.timedelta(days=1)
    return d

def cargar_csv(ruta: Path) -> list[dict]:
    if not Path(ruta).exists():
        return []
    out = []
    with open(ruta, encoding='utf-8', newline='') as fh:
        for r in csv.DictReader(fh):
            try:
                out.append({'fecha': dt.date.fromisoformat(r['fecha']), 'hora': r.get('hora_ny') or '', 'tipo': r['tipo'], 'evento': r['evento'], 'importancia': int(r['importancia']), 'detalle': '', 'fuente': r.get('fuente', ''), 'verificado_el': r.get('verificado_el', '')})
            except (KeyError, ValueError):
                continue
    return out

def _uno(t: str) -> tuple[str, dt.date | None]:
    try:
        import datos as dm
        r = (dm.copias('ficha').get(t) or {'v': {}})['v'].get('reporte')
        if r and dt.date.fromisoformat(str(r)[:10]) >= dt.date.today():
            return (t, dt.date.fromisoformat(str(r)[:10]))
    except Exception:
        pass
    try:
        import yfinance as yf
        c = yf.Ticker(t).calendar
        fechas = c.get('Earnings Date') if isinstance(c, dict) else None
        hoy = dt.date.today()
        futuras = sorted((f for f in fechas or [] if isinstance(f, dt.date) and f >= hoy))
        return (t, futuras[0] if futuras else None)
    except Exception:
        return (t, None)

def traer_resultados(tickers: list[str]) -> dict[str, dt.date]:
    if not tickers:
        return {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        return {t: f for t, f in ex.map(_uno, tickers) if f}

def eventos(desde: dt.date, hasta: dt.date, ruta_csv: Path, resultados: dict[str, dt.date] | None=None, propios: set[str] | None=None) -> list[dict]:
    out = [e for e in cargar_csv(ruta_csv) if desde <= e['fecha'] <= hasta]
    m = dt.date(desde.year, desde.month, 1)
    while m <= hasta:
        v = vencimiento_opciones(m.year, m.month)
        if desde <= v <= hasta:
            trim = m.month in (3, 6, 9, 12)
            out.append({'fecha': v, 'hora': '', 'tipo': 'opciones', 'importancia': 2, 'detalle': '', 'fuente': 'regla: tercer viernes', 'evento': 'Vencimiento trimestral de opciones y futuros (triple witching)' if trim else 'Vencimiento mensual de opciones'})
        m = dt.date(m.year + (m.month == 12), m.month % 12 + 1, 1)
    for t, f in (resultados or {}).items():
        if desde <= f <= hasta:
            out.append({'fecha': f, 'hora': '', 'tipo': 'resultados', 'evento': f'Resultados de {t}', 'importancia': 2, 'detalle': 'En tu cartera' if t in (propios or set()) else 'En tu watchlist', 'fuente': 'yfinance (no oficial)'})
    return sorted(out, key=lambda e: (e['fecha'], -e['importancia'], e['evento']))

def titulares(dias: list[dict], evs: list[dict]) -> list[str]:
    t = []
    for d in dias:
        if d['estado'] == 'cerrado':
            t.append(f"{fmt(d['fecha']).capitalize()}: la bolsa de EE.UU. está CERRADA ({d['motivo']}).")
        elif d['estado'] == 'media':
            t.append(f"{fmt(d['fecha']).capitalize()}: media jornada, cierra a las {d['cierre']} hora de Nueva York ({d['motivo']}). Suele haber poco volumen.")
    for e in evs:
        if e['importancia'] >= 3:
            t.append(f"{fmt(e['fecha']).capitalize()}: {e['evento']}" + (f" ({e['hora']} hora de Nueva York)" if e['hora'] else '') + '.')
    return t

def texto_semana(lunes: dt.date, evs: list[dict]) -> str:
    dias = semana(lunes)
    lin = [f"SEMANA del {lunes.day}/{lunes.month} al {dias[-1]['fecha'].day}/{dias[-1]['fecha'].month} (bolsa de EE.UU.)"]
    for d in dias:
        est = 'abre normal' if d['estado'] == 'abre' else f"CERRADA ({d['motivo']})" if d['estado'] == 'cerrado' else f"MEDIA JORNADA, cierra {d['cierre']} ({d['motivo']})" if d['estado'] == 'media' else 'sin datos del calendario'
        lin.append(f"• {fmt(d['fecha'])}: {est}")
        for e in (x for x in evs if x['fecha'] == d['fecha']):
            lin.append(f"    ▸ {e['evento']}" + (f" ({e['hora']} NY)" if e['hora'] else '') + (f" · {e['detalle']}" if e['detalle'] else ''))
    grandes = [e for e in evs if e['importancia'] >= 3 and lunes <= e['fecha'] <= dias[-1]['fecha']]
    if grandes:
        lin.append('Lo que más puede mover el mercado: ' + '; '.join((f"{fmt(e['fecha'])} {e['evento']}" for e in grandes)) + '.')
    elif all((d['estado'] == 'abre' for d in dias)):
        lin.append('Semana normal: sin feriados ni eventos grandes con fecha fija.')
    lin.append('Solo noticias con fecha fija: las sorpresas no se pueden anticipar. Información, no asesoramiento.')
    return '\n'.join(lin)

def aviso_proximo(hoy: dt.date) -> str | None:
    n = hoy + dt.timedelta(days=1)
    while n.weekday() >= 5:
        n += dt.timedelta(days=1)
    lista = []
    while len(lista) < 3:
        d = dia(n)
        if d['estado'] in ('cerrado', 'media'):
            lista.append(d)
            n += dt.timedelta(days=1)
            while n.weekday() >= 5:
                n += dt.timedelta(days=1)
        else:
            break
    if not lista:
        return None
    frases = []
    for d in lista:
        cuando = f"Mañana ({fmt(d['fecha'])})" if d['fecha'] == hoy + dt.timedelta(days=1) else fmt(d['fecha']).capitalize()
        if d['estado'] == 'cerrado':
            frases.append(f"{cuando} la bolsa de EE.UU. está CERRADA: {d['motivo']}.")
        else:
            frases.append(f"{cuando} es media jornada: cierra a las {d['cierre']} hora de Nueva York ({d['motivo']}).")
    return 'AVISO DE BOLSA\n' + '\n'.join(frases) + '\nSi tenés órdenes pendientes, revisalas: no se ejecutan con la bolsa cerrada y con poco volumen los precios pueden moverse más.'

def dias_sin_verificar(ruta: Path, hoy: dt.date) -> int | None:
    viejas = []
    for e in cargar_csv(ruta):
        if e['fecha'] >= hoy:
            try:
                viejas.append((hoy - dt.date.fromisoformat(e['verificado_el'])).days)
            except ValueError:
                viejas.append(9999)
    return max(viejas) if viejas else None
