from __future__ import annotations
import datetime as dt
import io
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd
import datos as dm
import oportunidades as op
SECTORES_ES = {'Financials': 'Finanzas', 'Consumer Staples': 'Consumo básico', 'Energy': 'Energía', 'Industrials': 'Industria', 'Utilities': 'Servicios públicos', 'Health Care': 'Salud', 'Information Technology': 'Tecnología', 'Consumer Discretionary': 'Consumo discrecional', 'Materials': 'Materiales', 'Real Estate': 'Inmobiliario', 'Communication Services': 'Comunicaciones'}
SECTORES_YAHOO_ES = {'Technology': 'Tecnología', 'Financial Services': 'Finanzas', 'Healthcare': 'Salud', 'Consumer Cyclical': 'Consumo discrecional', 'Consumer Defensive': 'Consumo básico', 'Industrials': 'Industria', 'Energy': 'Energía', 'Utilities': 'Servicios públicos', 'Real Estate': 'Inmobiliario', 'Basic Materials': 'Materiales', 'Communication Services': 'Comunicaciones'}
URL_SP500 = 'https://en.wikipedia.org/wiki/List_of_S%26P_500_companies'

def universo(ruta: Path, max_dias: int=30) -> pd.DataFrame:
    if ruta.exists() and (dt.datetime.now() - dt.datetime.fromtimestamp(ruta.stat().st_mtime)).days < max_dias:
        return pd.read_csv(ruta)
    try:
        req = urllib.request.Request(URL_SP500, headers={'User-Agent': 'Mozilla/5.0 (mi-cartera, uso personal)'})
        html = urllib.request.urlopen(req, timeout=25).read().decode('utf-8')
        t = pd.read_html(io.StringIO(html))[0]
        u = pd.DataFrame({'ticker': t['Symbol'].astype(str).str.replace('.', '-', regex=False), 'empresa': t['Security'], 'sector': t['GICS Sector']})
        ruta.parent.mkdir(exist_ok=True)
        u.to_csv(ruta, index=False)
        return u
    except Exception:
        if ruta.exists():
            return pd.read_csv(ruta)
        raise

def _info(ticker: str) -> tuple[str, dict]:
    try:
        i = dm.yf.Ticker(ticker).info
        return (ticker, {k: i.get(k) for k in dm._INFO})
    except Exception:
        return (ticker, {})

def _num(x):
    return op._num(x)

def pasa_basicos(i: dict, b: dict, r: dict) -> bool:
    cap, mg, fcf = (_num(i.get('marketCap')), _num(i.get('profitMargins')), _num(i.get('freeCashflow')))
    pe = _num(i.get('forwardPE')) or _num(i.get('trailingPE'))
    nan = _num(i.get('numberOfAnalystOpinions')) or 0
    beta = _num(i.get('beta'))
    if cap is None or cap < b['capitalizacion_min_millones'] * 1000000.0:
        return False
    if mg is None or mg <= 0 or fcf is None or (fcf <= 0):
        return False
    if pe is None or pe > r['valor']['pe_mercado'] or pe < r['valor']['pe_dudoso']:
        return False
    if nan < r['margen_analistas']['analistas_minimos']:
        return False
    return not (beta is not None and beta > b['beta_max'])

def per_por_rubro(infos: dict[str, dict], pe_max: float=100) -> pd.DataFrame:
    filas = [(i.get('sector'), _num(i.get('forwardPE'))) for i in infos.values() if i]
    d = pd.DataFrame([(s, p) for s, p in filas if s and p is not None and (0 < p <= pe_max)], columns=['sector', 'pe'])
    if d.empty:
        return pd.DataFrame(columns=['fecha', 'sector', 'mediana', 'empresas'])
    g = d.groupby('sector')['pe'].agg(['median', 'count']).reset_index()
    return pd.DataFrame({'fecha': dt.date.today().isoformat(), 'sector': g['sector'], 'mediana': g['median'].round(1), 'empresas': g['count']})

def guardar_per_rubro(raiz: Path, infos: dict[str, dict]) -> pd.DataFrame:
    t = per_por_rubro(infos)
    if len(t) >= 5:
        t.to_csv(raiz / 'data' / 'per_rubro.csv', index=False)
    return t

def cargar_per_rubro(raiz: Path) -> dict[str, dict]:
    r = raiz / 'data' / 'per_rubro.csv'
    if not r.exists():
        return {}
    t = pd.read_csv(r)
    return {x.sector: {'mediana': float(x.mediana), 'empresas': int(x.empresas), 'fecha': str(x.fecha)} for x in t.itertuples()}

def buscar(ruta_universo: Path, reglas: dict, excluir: set[str], progreso=None, raiz: Path | None=None) -> tuple[pd.DataFrame, dict]:
    b = reglas['busqueda']
    avisar = progreso or (lambda *_: None)
    todo = universo(ruta_universo)
    u = todo[todo['sector'].isin(b['sectores']) & ~todo['ticker'].isin(excluir)].reset_index(drop=True)
    conteo = {'universo': len(u)}
    avisar(f'Leyendo datos de {len(todo)} empresas…')
    with ThreadPoolExecutor(max_workers=8) as ex:
        infos_todo = dict(ex.map(_info, todo['ticker']))
    if raiz is not None:
        guardar_per_rubro(raiz, infos_todo)
    infos = {t: infos_todo.get(t, {}) for t in u['ticker']}
    sin_dato = [t for t, i in infos.items() if not i]
    pre = [t for t, i in infos.items() if i and pasa_basicos(i, b, reglas)]
    conteo.update(sin_dato=len(sin_dato), basicos=len(pre))
    avisar(f'{len(pre)} pasan los filtros básicos. Evaluando con las reglas de Oportunidades…')
    with ThreadPoolExecutor(max_workers=6) as ex:
        fichas = dict(ex.map(dm._ficha, pre))
        finanzas = dict(ex.map(dm._estados, pre))
        calidad = dict(ex.map(dm._calidad, pre))
    filas, hoy = ([], dt.date.today())
    sector = dict(zip(u['ticker'], u['sector']))
    for t in pre:
        f = fichas.get(t, {})
        if 'hist' not in f:
            continue
        tec = op.tecnica(f['hist'], reglas['precio']['ventana_estructura_ruedas'])
        rep = None
        if f.get('reporte') is not None:
            try:
                d = (pd.Timestamp(f['reporte']).date() - hoy).days
                rep = d if d >= 0 else None
            except Exception:
                rep = None
        cal = op.calidad(f['info'], calidad.get(t, {}), reglas)
        ev = op.evaluar(tec, f['info'], finanzas.get(t, {}), rep, None, reglas, cal)
        filas.append(dict(ticker=t, empresa=f['info'].get('longName') or t, sector=sector.get(t, ''), ev=ev, t=tec, pe=_num(f['info'].get('forwardPE'))))
    oportunidades = [x for x in filas if x['ev']['barata'] and x['ev']['fund_ok'] and (x['ev']['veredicto'] in ('OPORTUNIDAD', 'ESPERA TECNICA'))]
    conteo.update(evaluadas=len(filas), oportunidad=len(oportunidades))

    def puntaje(x):
        return (x['ev']['veredicto'] != 'OPORTUNIDAD', -x['ev']['n_ok'], x['pe'] or 99)
    oportunidades.sort(key=puntaje)
    por_sector: dict[str, int] = {}
    top = []
    for x in oportunidades:
        if por_sector.get(x['sector'], 0) < b.get('max_por_sector', 99) and len(top) < b['max_candidatas']:
            top.append(x)
            por_sector[x['sector']] = por_sector.get(x['sector'], 0) + 1
    conteo['elegidas'] = len(top)
    return (pd.DataFrame({'fecha': hoy.isoformat(), 'ticker': [x['ticker'] for x in top], 'empresa': [x['empresa'] for x in top], 'sector': [x['sector'] for x in top], 'tipo': [x['ev']['tipo'] for x in top], 'negocio': [x['ev']['n_ok'] for x in top]}), conteo)

def buscar_y_guardar(raiz: Path, reglas: dict, excluir: set[str], progreso=None) -> tuple[pd.DataFrame, dict, list[str]]:
    ruta, ruta_hist = (raiz / 'data' / 'candidatas.csv', raiz / 'data' / 'candidatas_historial.csv')
    hist = pd.read_csv(ruta_hist, dtype=str) if ruta_hist.exists() else pd.DataFrame(columns=['fecha', 'ticker'])
    nuevas, conteo = buscar(raiz / 'data' / 'universo_sp500.csv', reglas, excluir, progreso=progreso, raiz=raiz)
    nuevas.to_csv(ruta, index=False)
    (raiz / 'data' / 'busqueda_ultima.txt').write_text(dt.date.today().isoformat())
    estrenos = [t for t in nuevas['ticker'] if t not in set(hist['ticker'])]
    if len(nuevas):
        pd.concat([hist, nuevas[['fecha', 'ticker']]], ignore_index=True).to_csv(ruta_hist, index=False)
    return (nuevas, conteo, estrenos)

def ultima_busqueda(raiz: Path) -> dt.date | None:
    ruta, ruta_hist = (raiz / 'data' / 'candidatas.csv', raiz / 'data' / 'candidatas_historial.csv')
    fechas = []
    marca = raiz / 'data' / 'busqueda_ultima.txt'
    if marca.exists() and marca.read_text().strip():
        fechas.append(dt.date.fromisoformat(marca.read_text().strip()))
    for r in (ruta, ruta_hist):
        if r.exists():
            f = pd.read_csv(r, dtype=str)
            if len(f):
                fechas.append(dt.date.fromisoformat(f['fecha'].max()))
    return max(fechas) if fechas else None
