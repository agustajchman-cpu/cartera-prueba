from __future__ import annotations
import tomllib
from pathlib import Path
import numpy as np
import pandas as pd
DIAS = {'s1': 5, 's4': 20, 's13': 65, 's52': 252}
NOMBRE = {'s1': '1 semana', 's4': '4 semanas', 's13': '13 semanas', 's52': '52 semanas'}
CIERRE = ('s1', 's4')

def cargar_reglas(ruta: Path) -> dict:
    with open(ruta, 'rb') as f:
        return tomllib.load(f)['alertas']

def traer_cierres(tickers: list[str], periodo: str='3y') -> dict[str, pd.Series]:
    import yfinance as yf
    if not tickers:
        return {}
    try:
        d = yf.download(list(tickers), period=periodo, interval='1d', auto_adjust=True, progress=False, group_by='column')['Close']
    except (KeyError, ValueError, TypeError):
        return {}
    if isinstance(d, pd.Series):
        d = d.to_frame(tickers[0])
    out = {}
    for t in d.columns:
        s = d[t].dropna()
        if len(s) > 60:
            out[str(t)] = s
    return out

def volatilidad_semanal(s: pd.Series) -> float:
    w = s.resample('W-FRI').last().pct_change().dropna().tail(52)
    return float(w.std() * 100) if len(w) >= 20 else float('nan')

def perfil(vol: float, r: dict) -> tuple[str, float]:
    if not np.isfinite(vol) or vol < r['vol_media']:
        return ('baja', float(r['mult_baja']))
    if vol < r['vol_alta']:
        return ('media', float(r['mult_media']))
    return ('alta', float(r['mult_alta']))

def _magnitudes(s: pd.Series, direccion: str) -> dict[str, pd.Series]:
    out = {}
    for k, d in DIAS.items():
        if k == 's1':
            ch = (s / s.shift(d) - 1) * 100
        elif direccion == 'baja':
            ch = (s / s.rolling(d + 1, min_periods=d + 1).max() - 1) * 100
        else:
            ch = (s / s.rolling(d + 1, min_periods=d + 1).min() - 1) * 100
        out[k] = -ch if direccion == 'baja' else ch
    return out

def analizar(s: pd.Series, r: dict, direccion: str) -> dict:
    vol = volatilidad_semanal(s)
    nom_perfil, mult = perfil(vol, r)
    pisos = {k: (r[direccion][k][0] * mult, r[direccion][k][1] * mult) for k in DIAS}
    mag = _magnitudes(s, direccion)
    nivel = {}
    for k in DIAS:
        m = mag[k].to_numpy()
        niv = np.where(m >= pisos[k][1], 2, np.where(m >= pisos[k][0], 1, 0))
        nivel[k] = np.where(np.isnan(m), 0, niv)
    n = len(s)
    episodios, ep, sin_aviso = ([], None, 0)
    for i in range(1, n):
        cruces = [k for k in DIAS if nivel[k][i] == 2 and nivel[k][i - 1] < 2]
        if ep is None and cruces:
            k = max(cruces, key=lambda c: mag[c].iloc[i] / pisos[c][1])
            d = DIAS[k]
            if k == 's1':
                base_precio, base_fecha = (float(s.iloc[i - d]), s.index[i - d])
            else:
                ventana = s.iloc[max(0, i - d):i + 1]
                pos = ventana.idxmax() if direccion == 'baja' else ventana.idxmin()
                base_precio, base_fecha = (float(ventana.loc[pos]), pos)
            ib = s.index.get_loc(base_fecha)
            previo = s.iloc[max(0, ib - DIAS['s13']):ib + 1]
            caida_previa = (float(s.loc[base_fecha]) / float(previo.max()) - 1) * 100
            ep = {'direccion': direccion, 'inicio': s.index[i], 'ventana': NOMBRE[k], 'mag_inicio': float(mag[k].iloc[i]), 'precio_inicio': float(s.iloc[i]), 'base_precio': base_precio, 'base_fecha': base_fecha, 'mag_max': float(mag[k].iloc[i]), 'fin': None, 'abierto': True, 'caida_previa': caida_previa, 'rebote': direccion == 'suba' and caida_previa <= -r.get('rebote_caida_previa_pct', 15)}
            sin_aviso = 0
        elif ep is not None:
            vals = [float(mag[k].iloc[i]) for k in DIAS if not np.isnan(mag[k].iloc[i])]
            if vals:
                ep['mag_max'] = max(ep['mag_max'], max(vals))
            if all((nivel[k][i] == 0 for k in CIERRE)):
                sin_aviso += 1
                if sin_aviso >= r['dias_cierre']:
                    ep['fin'], ep['abierto'] = (s.index[i], False)
                    episodios.append(ep)
                    ep, sin_aviso = (None, 0)
            else:
                sin_aviso = 0
    if ep is not None:
        episodios.append(ep)
    hoy = {}
    for k, d in DIAS.items():
        if len(s) <= d:
            base_p, base_f = (None, None)
        elif k == 's1':
            base_p, base_f = (float(s.iloc[-1 - d]), s.index[-1 - d])
        else:
            v = s.iloc[-(d + 1):]
            pos = v.idxmax() if direccion == 'baja' else v.idxmin()
            base_p, base_f = (float(v.loc[pos]), pos)
        hoy[k] = {'mag': None if np.isnan(mag[k].iloc[-1]) else float(mag[k].iloc[-1]), 'nivel': int(nivel[k][-1]), 'aviso': pisos[k][0], 'alerta': pisos[k][1], 'base': base_p, 'base_fecha': base_f}
    ult = s.tail(DIAS['s52'] + 1)
    return {'episodios': episodios, 'hoy': hoy, 'perfil': nom_perfil, 'mult': mult, 'vol': vol, 'precio': float(s.iloc[-1]), 'fecha': s.index[-1], 'dist_max52': (float(s.iloc[-1]) / float(ult.max()) - 1) * 100, 'dist_min52': (float(s.iloc[-1]) / float(ult.min()) - 1) * 100}

def analizar_todo(cierres: dict[str, pd.Series], r: dict) -> dict[str, dict]:
    return {t: {'baja': analizar(s, r, 'baja'), 'suba': analizar(s, r, 'suba')} for t, s in cierres.items()}
FUERTE_V = ('s13', 's52')
MEDIA_V = ('s1', 's4')
DESDE = {'baja': {'s1': 'en la semana', 's4': 'desde su máximo del mes', 's13': 'desde su máximo de 3 meses', 's52': 'desde su máximo del año'}, 'suba': {'s1': 'en la semana', 's4': 'desde su mínimo del mes', 's13': 'desde su mínimo de 3 meses', 's52': 'desde su mínimo del año'}}

def niveles(res: dict) -> list[dict]:
    out = []
    for t, d in res.items():
        for dire in ('baja', 'suba'):
            x = d[dire]
            h = x['hoy']
            fuerte = [k for k in FUERTE_V if h[k]['nivel'] == 2]
            media = [k for k in MEDIA_V if h[k]['nivel'] >= 1] + [k for k in FUERTE_V if h[k]['nivel'] == 1]
            cand, niv = (fuerte, 'fuerte') if fuerte else (media, 'media') if media else ([], None)
            if not niv:
                continue
            k = max(cand, key=lambda c: h[c]['mag'] / h[c]['alerta'])
            out.append({'ticker': t, 'direccion': dire, 'nivel': niv, 'ventana': k, 'desde': DESDE[dire][k], 'cambio': -h[k]['mag'] if dire == 'baja' else h[k]['mag'], 'base_precio': h[k]['base'], 'base_fecha': h[k]['base_fecha'], 'piso': h[k]['alerta'], 'precio_hoy': x['precio'], 'perfil': x['perfil'], 'dist_max52': x['dist_max52']})
    return sorted(out, key=lambda e: (e['nivel'] != 'fuerte', e['direccion'] != 'baja', -abs(e['cambio'])))

def principal(niv: list[dict]) -> dict[str, dict]:
    out = {}
    for e in niv:
        out.setdefault(e['ticker'], e)
    return out

def etiqueta(e: dict) -> str:
    ic = {('baja', 'fuerte'): '🔴', ('baja', 'media'): '🟠', ('suba', 'fuerte'): '🟢', ('suba', 'media'): '🔵'}[e['direccion'], e['nivel']]
    return f"{ic} {('Baja' if e['direccion'] == 'baja' else 'Suba')} {e['nivel']} · {e['cambio']:+.0f}% {e['desde']}"

def clave_fuerte(e: dict) -> str:
    return f"{e['ticker']}|{e['direccion']}"

def episodios_abiertos(res: dict) -> list[dict]:
    out = []
    for t, d in res.items():
        for dire in ('baja', 'suba'):
            x = d[dire]
            for e in x['episodios']:
                if e['abierto']:
                    cambio = (x['precio'] / e['base_precio'] - 1) * 100
                    mag_hoy = -cambio if dire == 'baja' else cambio
                    out.append({'ticker': t, **e, 'mag_hoy': mag_hoy, 'precio_hoy': x['precio'], 'perfil': x['perfil'], 'dist_max52': x['dist_max52'], 'dist_min52': x['dist_min52']})
    return sorted(out, key=lambda e: e['mag_hoy'], reverse=True)

def con_compra(abiertas: list[dict], pos: pd.DataFrame) -> list[dict]:
    g = pos.groupby('ticker').agg(cant=('cantidad', 'sum'), costo=('costo_total_usd', 'sum'), cuentas=('cuenta', lambda s: set(s)))
    out = []
    for e in abiertas:
        e = dict(e)
        if e['ticker'] in g.index:
            r = g.loc[e['ticker']]
            e['vs_compra'] = (e['precio_hoy'] / (r['costo'] / r['cant']) - 1) * 100
            e['costo_estimado'] = r['cuentas'] == {'Cuenta 2'}
        out.append(e)
    return out

def en_observacion(res: dict) -> list[dict]:
    out = []
    for t, d in res.items():
        for dire in ('baja', 'suba'):
            x = d[dire]
            if any((e['abierto'] for e in x['episodios'])):
                continue
            av = [(k, v) for k, v in x['hoy'].items() if v['nivel'] == 1]
            if av:
                k, v = max(av, key=lambda kv: kv[1]['mag'] / kv[1]['alerta'])
                out.append({'ticker': t, 'direccion': dire, 'ventana': NOMBRE[k], 'mag': v['mag'], 'aviso': v['aviso'], 'alerta': v['alerta'], 'perfil': x['perfil']})
    return sorted(out, key=lambda e: e['mag'] / e['alerta'], reverse=True)

def clave(e: dict) -> str:
    return f"{e['ticker']}|{e['direccion']}|{pd.Timestamp(e['inicio']).date().isoformat()}"
