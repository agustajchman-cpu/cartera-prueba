from __future__ import annotations
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd
import streamlit as st
import yfinance as yf
import guardado as gd
try:
    from trading_skills.fundamentals import get_fundamentals
    from trading_skills.risk import calculate_risk_metrics
    from trading_skills.technicals import compute_raw_indicators
    SKILLS_OK = True
except Exception:
    SKILLS_OK = False

def _historia(ticker: str, periodo: str='1y') -> pd.DataFrame:
    h = yf.Ticker(ticker).history(period=periodo, auto_adjust=False)
    return h.dropna(subset=['Close'])

def _uno(ticker: str) -> tuple[str, dict]:
    try:
        h = _historia(ticker)
        if len(h) < 2:
            return (ticker, {'error': 'sin datos'})
        return (ticker, {'price': float(h['Close'].iloc[-1]), 'prev': float(h['Close'].iloc[-2]), 'hi52': float(h['High'].max()), 'lo52': float(h['Low'].min()), 'fecha': h.index[-1].date().isoformat()})
    except Exception as e:
        return (ticker, {'error': str(e)[:100]})

@st.cache_data(ttl=300, show_spinner='Trayendo precios...')
def precios(tickers: tuple[str, ...]) -> dict:
    with ThreadPoolExecutor(max_workers=8) as ex:
        res = dict(ex.map(_uno, tickers))
    return {t: d for t, d in res.items() if 'error' not in d} | {'_errores': {t: d['error'] for t, d in res.items() if 'error' in d}}

@st.cache_data(ttl=86400, show_spinner=False)
def nombre_actual(ticker: str) -> str | None:
    c = copias('ficha').get(ticker)
    if c and (c['v'].get('info') or {}).get('longName'):
        return c['v']['info']['longName']
    try:
        info = yf.Ticker(ticker).info
        return info.get('longName') or info.get('shortName')
    except Exception:
        return None

@st.cache_data(ttl=86400, show_spinner='Trayendo nombres...')
def nombres(tickers: tuple[str, ...]) -> dict:
    with ThreadPoolExecutor(max_workers=8) as ex:
        return dict(zip(tickers, ex.map(nombre_actual, tickers)))

def _rsi(c: pd.Series, n: int=14) -> float | None:
    d = c.diff().dropna()
    if len(d) < n + 1:
        return None
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean().iloc[-1]
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean().iloc[-1]
    return float(100 - 100 / (1 + up / dn)) if dn else 100.0

@st.cache_data(ttl=300, show_spinner=False)
def minis(tickers: tuple[str, ...]) -> dict:
    try:
        cierres = yf.download(list(tickers), period='1y', auto_adjust=False, progress=False, threads=True)['Close']
    except Exception:
        return {}
    out = {}
    for t in tickers:
        if t in cierres.columns:
            c = cierres[t].dropna()
            if len(c) > 20:
                out[t] = {'serie': [float(x) for x in c.tail(60)], 'rsi': _rsi(c)}
    return out

@st.cache_data(ttl=300, show_spinner=False)
def serie(ticker: str, periodo: str='1y') -> pd.DataFrame:
    return _historia(ticker, periodo)

@st.cache_data(ttl=300, show_spinner='Trayendo el gráfico...')
def serie_i(ticker: str, periodo: str, intervalo: str) -> pd.DataFrame:
    try:
        h = yf.Ticker(ticker).history(period=periodo, interval=intervalo, auto_adjust=False)
        return h.dropna(subset=['Close'])
    except Exception:
        return pd.DataFrame()

@gd.en_disco('precio')
def tecnico(ticker: str) -> dict:
    h = _historia(ticker)
    if h.empty:
        return {}
    out = {'sma200': float(h['Close'].tail(200).mean()) if len(h) >= 200 else None}
    ret = h['Close'].pct_change().dropna()
    out['vol_anual'] = float(ret.std() * 252 ** 0.5 * 100)
    if SKILLS_OK:
        try:
            out |= {k: v for k, v in compute_raw_indicators(h).items() if v is not None}
        except Exception as e:
            out['error_skill'] = str(e)[:100]
    return out

@gd.en_disco('dia')
def fundamental(ticker: str) -> dict:
    if not SKILLS_OK:
        return {}
    try:
        out = dict(get_fundamentals(ticker, 'info').get('info') or {})
    except Exception:
        return {}
    if not out.get('targetMeanPrice'):
        try:
            out['targetMeanPrice'] = yf.Ticker(ticker).info.get('targetMeanPrice')
        except Exception:
            pass
    return out

@gd.en_disco('dia')
def riesgo(ticker: str) -> dict:
    if not SKILLS_OK:
        return {}
    try:
        r = calculate_risk_metrics(ticker, '1y')
        return {} if 'error' in r else r
    except Exception:
        return {}

@gd.en_disco('precio')
def desde_compra(ticker: str, fecha_iso: str) -> dict:
    h = yf.Ticker(ticker).history(start=fecha_iso, auto_adjust=False).dropna(subset=['Close'])
    if h.empty:
        return {}
    return {'max': float(h['High'].max()), 'min': float(h['Low'].min())}
import datetime as _dt
import json as _json
import threading as _th
_RESPALDO = Path(__file__).resolve().parents[1] / 'data' / 'respaldo_datos.json'
_lock = _th.Lock()

class _Incompleto(Exception):

    def __init__(self, res):
        super().__init__('incompleto')
        self.res = res

def _json_ok(x):
    try:
        return float(x)
    except Exception:
        return str(x)
DIAS_COPIA = 7
COPIA_PRIMERO = os.environ.get('MI_CARTERA_COPIA_PRIMERO') == '1'
DIAS_COPIA_WEB = 15

def copias(tipo: str) -> dict:
    if not COPIA_PRIMERO:
        return {}
    try:
        desde = (_dt.date.today() - _dt.timedelta(days=DIAS_COPIA_WEB)).isoformat()
        return {t: c for t, c in _json.loads(_RESPALDO.read_text(encoding='utf-8')).get(tipo, {}).items() if c['fecha'] >= desde}
    except Exception:
        return {}

def _sumar_copias(res: dict, cop: dict, tickers) -> dict:
    return res | {t: dict(cop[t]['v'], _respaldo=cop[t]['fecha']) for t in tickers if t in cop}

def respaldar(tipo: str, res: dict, bueno, quitar=(), marcar=None, secundaria=None) -> tuple[dict, list[str]]:
    hoy = _dt.date.today().isoformat()
    with _lock:
        try:
            todo = _json.loads(_RESPALDO.read_text(encoding='utf-8')) if _RESPALDO.exists() else {}
        except Exception:
            todo = {}
        guardado = todo.setdefault(tipo, {})
        faltan, cambio = ([], False)
        for t, v in res.items():
            if bueno(v):
                if guardado.get(t, {}).get('fecha') != hoy:
                    guardado[t] = {'fecha': hoy, 'v': {k: x for k, x in v.items() if k not in quitar}}
                    cambio = True
            else:
                viejo = guardado.get(t)
                reciente = viejo and (_dt.date.today() - _dt.date.fromisoformat(viejo['fecha'])).days <= DIAS_COPIA
                sec = None
                if not reciente and secundaria:
                    try:
                        sec = secundaria(t, v, viejo)
                    except Exception:
                        sec = None
                if sec:
                    res[t] = sec
                elif viejo:
                    res[t] = marcar(v, viejo) if marcar else dict(viejo['v'], _respaldo=viejo['fecha'])
                else:
                    faltan.append(t)
        if cambio:
            _RESPALDO.parent.mkdir(exist_ok=True)
            _RESPALDO.write_text(_json.dumps(todo, default=_json_ok, ensure_ascii=False), encoding='utf-8')
    return (res, faltan)

def _sec_calidad(t, v, viejo):
    import fuentes2 as f2
    c = f2.calidad(t)
    if not c:
        return None
    if viejo and viejo['v'].get('hasta') == c.get('hasta') and (viejo['v'].get('norm4') is not None):
        c['norm4'] = viejo['v']['norm4']
    if viejo and (not c.get('bpa_fut')):
        c['bpa_fut'] = viejo['v'].get('bpa_fut')
    return dict(c, _fuente='SEC y Nasdaq')

def _sec_estados(t, v, viejo):
    import fuentes2 as f2
    e = f2.estados(t)
    return dict(e, _fuente='SEC') if e else None

def _sec_ficha(t, v, viejo):
    import fuentes2 as f2
    px = float(v['hist']['Close'].iloc[-1]) if 'hist' in v else None
    i = f2.info(t, px)
    if not i:
        return None
    base = dict((viejo or {}).get('v', {}).get('info') or {})
    base.update({k: x for k, x in i.items() if x is not None})
    out = dict(v, info=dict(base, _fuente='SEC y Nasdaq'))
    if out.get('reporte') is None and viejo:
        out['reporte'] = viejo['v'].get('reporte')
    return out

def _info_buena(i: dict) -> bool:
    return bool(i and (i.get('marketCap') or i.get('longName')) and (i.get('forwardPE') or i.get('trailingPE') or i.get('quoteType') == 'ETF'))
_INFO = ('longName', 'sector', 'forwardPE', 'trailingPE', 'revenueGrowth', 'earningsGrowth', 'totalDebt', 'ebitda', 'freeCashflow', 'targetMeanPrice', 'numberOfAnalystOpinions', 'beta', 'marketCap', 'dividendYield', 'quoteType', 'profitMargins', 'trailingEps', 'bookValue', 'debtToEquity', 'netIncomeToCommon', 'operatingCashflow', 'totalCash', 'currentRatio', 'forwardEps', 'recommendationMean', 'recommendationKey')

def _ttm(df, nombres: tuple[str, ...], cols) -> float | None:
    for nom in nombres:
        if df is not None and nom in df.index:
            v = df.loc[nom, cols]
            return None if v.isna().any() else float(v.sum())
    return None

def _calidad(ticker: str) -> tuple[str, dict]:
    out: dict = {}
    try:
        tk = yf.Ticker(ticker)
        try:
            qi = tk.quarterly_income_stmt
            cols = sorted(qi.columns, reverse=True)[:4]
            if len(cols) == 4:
                ni = _ttm(qi, ('Net Income Common Stockholders', 'Net Income'), cols)
                nr = _ttm(qi, ('Normalized Income',), cols)
                if ni is not None and nr is not None:
                    out.update(ni4=ni, norm4=nr, hasta=pd.Timestamp(cols[0]).date().isoformat())
        except Exception:
            pass
        try:
            qc = tk.quarterly_cashflow
            cols = sorted(qc.columns, reverse=True)[:4]
            if len(cols) == 4:
                o, c = (_ttm(qc, ('Operating Cash Flow',), cols), _ttm(qc, ('Capital Expenditure',), cols))
                if o is not None and c is not None:
                    out.update(ocf4=o, capex4=c)
        except Exception:
            pass
        try:
            ee = tk.earnings_estimate
            if ee is not None and '+1y' in ee.index:
                f = ee.loc['+1y']
                out['bpa_fut'] = {'bajo': f.get('low'), 'medio': f.get('avg'), 'alto': f.get('high'), 'analistas': f.get('numberOfAnalysts'), 'metodo': f.get('methodology')}
        except Exception:
            pass
        try:
            et = tk.eps_trend
            if et is not None and '+1y' in et.index:
                out['bpa_hoy'], out['bpa_90d'] = (et.loc['+1y', 'current'], et.loc['+1y', '90daysAgo'])
        except Exception:
            pass
    except Exception:
        pass
    return (ticker, out)

@gd.en_disco('dia', bueno=lambda v: bool(v[1]))
def _calidad_g(ticker: str) -> tuple[str, dict]:
    return _calidad(ticker)

def calidad(tickers: tuple[str, ...]) -> dict:
    cop = copias('calidad')
    with ThreadPoolExecutor(max_workers=6) as ex:
        res, _ = respaldar('calidad', dict(ex.map(_calidad_g, [t for t in tickers if t not in cop])), bool, secundaria=_sec_calidad)
    return _sumar_copias(res, cop, tickers)

def _fila(df, nombres: tuple[str, ...], n: int) -> list[float]:
    try:
        for nom in nombres:
            if nom in df.index:
                vals = [float(x) for x in df.loc[nom].dropna().tolist()[:n]]
                if vals:
                    return vals
    except Exception:
        pass
    return []

def _estados(ticker: str) -> tuple[str, dict]:
    out: dict = {}
    try:
        tk = yf.Ticker(ticker)
        try:
            ing = _fila(tk.income_stmt, ('Total Revenue', 'Operating Revenue'), 3)
            if ing:
                out['ingresos'] = ing
        except Exception:
            pass
        try:
            bal = tk.balance_sheet
            a = _fila(bal, ('Total Assets',), 1)
            p = _fila(bal, ('Total Liabilities Net Minority Interest', 'Total Liabilities'), 1)
            if a and p:
                out['activos'], out['pasivos'] = (a[0], p[0])
        except Exception:
            pass
        try:
            bal, inc, caf = (tk.balance_sheet, tk.income_stmt, tk.cashflow)
            cmp = {'capital_trabajo': (bal, ('Working Capital',)), 'ganancias_retenidas': (bal, ('Retained Earnings',)), 'activos_tot': (bal, ('Total Assets',)), 'pasivos_tot': (bal, ('Total Liabilities Net Minority Interest', 'Total Liabilities')), 'activo_corr': (bal, ('Current Assets',)), 'pasivo_corr': (bal, ('Current Liabilities',)), 'deuda_lp': (bal, ('Long Term Debt',)), 'acciones': (bal, ('Ordinary Shares Number', 'Share Issued')), 'ebit': (inc, ('EBIT', 'Operating Income')), 'ventas': (inc, ('Total Revenue', 'Operating Revenue')), 'bruto': (inc, ('Gross Profit',)), 'neta': (inc, ('Net Income', 'Net Income Common Stockholders')), 'caja_op': (caf, ('Operating Cash Flow',))}
            out['anual'] = {k: _fila(df_, noms, 2) for k, (df_, noms) in cmp.items()}
        except Exception:
            pass
        try:
            cf = _fila(tk.cashflow, ('Capital Expenditure',), 2)
            if cf:
                out['capex'] = abs(cf[0])
                if len(cf) > 1:
                    out['capex_prev'] = abs(cf[1])
        except Exception:
            pass
    except Exception:
        pass
    return (ticker, out)

@gd.en_disco('dia', bueno=lambda v: bool(v[1].get('ingresos') or v[1].get('activos')))
def _estados_g(ticker: str) -> tuple[str, dict]:
    return _estados(ticker)

def estados_financieros(tickers: tuple[str, ...]) -> dict:
    cop = copias('estados')
    with ThreadPoolExecutor(max_workers=6) as ex:
        res, _ = respaldar('estados', dict(ex.map(_estados_g, [t for t in tickers if t not in cop])), lambda v: bool(v.get('ingresos') or v.get('activos')), secundaria=_sec_estados)
    return _sumar_copias(res, cop, tickers)

def _ficha(ticker: str) -> tuple[str, dict]:
    try:
        tk = yf.Ticker(ticker)
        h = tk.history(period='1y', auto_adjust=False).dropna(subset=['Close'])
        if len(h) < 60:
            return (ticker, {'error': f'historial corto ({len(h)} días)'})
        try:
            i = tk.info
        except Exception:
            i = {}
        reporte = None
        try:
            fechas = tk.calendar.get('Earnings Date') or []
            reporte = fechas[0] if fechas else None
        except Exception:
            pass
        return (ticker, {'hist': h, 'info': {k: i.get(k) for k in _INFO}, 'reporte': reporte})
    except Exception as e:
        return (ticker, {'error': str(e)[:100]})

def _ficha_vieja(v: dict, viejo: dict) -> dict:
    out = dict(v)
    out['info'] = dict(viejo['v'].get('info') or {}, _respaldo=viejo['fecha'])
    if out.get('reporte') is None:
        out['reporte'] = viejo['v'].get('reporte')
    return out

@gd.en_disco('precio', bueno=lambda v: 'hist' in v[1] and _info_buena(v[1].get('info') or {}))
def _ficha_g(ticker: str) -> tuple[str, dict]:
    return _ficha(ticker)

@gd.en_disco('precio', bueno=lambda v: 'hist' in v[1])
def _ficha_precios(ticker: str) -> tuple[str, dict]:
    try:
        h = _historia(ticker)
        return (ticker, {'hist': h, 'reporte': None} if len(h) >= 60 else {'error': f'historial corto ({len(h)} días)'})
    except Exception as e:
        return (ticker, {'error': str(e)[:100]})

def fichas(tickers: tuple[str, ...]) -> dict:
    cop = copias('ficha')
    with ThreadPoolExecutor(max_workers=6) as ex:
        res = dict(ex.map(_ficha_g, [t for t in tickers if t not in cop]))
        con_copia = {t: _ficha_vieja(v, cop[t]) if 'hist' in v else v for t, v in ex.map(_ficha_precios, [t for t in tickers if t in cop])}
    con_hist = {t: v for t, v in res.items() if 'hist' in v}
    con_hist, _ = respaldar('ficha', con_hist, lambda v: _info_buena(v.get('info') or {}), quitar=('hist',), marcar=_ficha_vieja, secundaria=_sec_ficha)
    res.update(con_hist)
    return res | con_copia

@st.cache_data(ttl=86400, show_spinner=False)
def sector_de(ticker: str) -> str:
    c = copias('ficha').get(ticker)
    if c and (c['v'].get('info') or {}).get('sector'):
        return c['v']['info']['sector']
    try:
        i = yf.Ticker(ticker).info
        if i.get('quoteType') == 'ETF':
            return 'ETF (diversificado)'
        return i.get('sector') or 'Sin dato'
    except Exception:
        return 'Sin dato'

@st.cache_data(ttl=86400, show_spinner=False)
def sectores(tickers: tuple[str, ...]) -> dict:
    with ThreadPoolExecutor(max_workers=8) as ex:
        return dict(zip(tickers, ex.map(sector_de, tickers)))
