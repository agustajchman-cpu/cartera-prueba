from __future__ import annotations
import tomllib
from pathlib import Path
import pandas as pd
OK, NO, NV = ('ok', 'no', 'nv')
MARCA = {OK: '✅', NO: '❌', NV: '❔'}
VEREDICTOS = ['OPORTUNIDAD', 'ESPERA TECNICA', 'ESPERA FUNDAMENTAL', 'ESPERAR', 'NO ENTRAR']

def cargar_reglas(ruta) -> dict:
    with open(Path(ruta), 'rb') as f:
        return tomllib.load(f)

def _num(x):
    try:
        v = float(x)
        return None if pd.isna(v) else v
    except (TypeError, ValueError):
        return None

def _rsi(c: pd.Series, n: int=14):
    d = c.diff().dropna()
    if len(d) < n + 1:
        return None
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean().iloc[-1]
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean().iloc[-1]
    if up == 0 and dn == 0:
        return 50.0
    return float(100 - 100 / (1 + up / dn)) if dn else 100.0

def _atr(h: pd.DataFrame, n: int=14):
    pc = h['Close'].shift(1)
    tr = pd.concat([h['High'] - h['Low'], (h['High'] - pc).abs(), (h['Low'] - pc).abs()], axis=1).max(axis=1)
    return float(tr.ewm(alpha=1 / n, adjust=False).mean().iloc[-1])

def pivotes(h: pd.DataFrame, w: int=5):
    hi, lo = (h['High'].values, h['Low'].values)
    altos, bajos = ([], [])
    for i in range(w, len(h) - w):
        if hi[i] == hi[i - w:i + w + 1].max():
            altos.append((i, float(hi[i])))
        if lo[i] == lo[i - w:i + w + 1].min():
            bajos.append((i, float(lo[i])))
    return (altos, bajos)

def cambio_estructura(h: pd.DataFrame, reciente: int=10):
    altos, _ = pivotes(h)
    if len(altos) < 2:
        return None
    (_, h1), (i2, h2) = (altos[-2], altos[-1])
    if not h2 < h1:
        return None
    c = h['Close'].values
    n = len(c)
    if c[-1] <= h2:
        return None
    for k in range(max(i2 + 1, n - reciente), n):
        if c[k] > h2 and c[k - 1] <= h2:
            return {'nivel': h2, 'ruedas': n - 1 - k}
    return None

def tecnica(h: pd.DataFrame, reciente: int=10) -> dict:
    h = h.dropna(subset=['Close'])
    c = h['Close']
    px = float(c.iloc[-1])
    anio = c[c.index.year == c.index[-1].year]
    vol50 = h['Volume'].tail(50).mean()
    return {'px': px, 'prev': float(c.iloc[-2]), 'dia': (px / float(c.iloc[-2]) - 1) * 100, 'semana': (px / float(c.iloc[-6]) - 1) * 100 if len(c) > 6 else None, 'ytd': (px / float(anio.iloc[0]) - 1) * 100, 'ma50': float(c.tail(50).mean()) if len(c) >= 50 else None, 'ma200': float(c.tail(200).mean()) if len(c) >= 200 else None, 'rsi': _rsi(c), 'vol_ratio': float(h['Volume'].iloc[-1] / vol50) if vol50 else None, 'max60': float(c.iloc[-61:-1].max()), 'min20': float(h['Low'].tail(20).min()), 'atr': _atr(h), 'max52': float(h['High'].max()), 'estructura': cambio_estructura(h, reciente)}

def _fmt_usd(x):
    if x is None:
        return 'n/d'
    a = abs(x)
    s = f'{a / 1000000000.0:,.1f} mil millones' if a >= 1000000000.0 else f'{a / 1000000.0:,.0f} millones' if a >= 1000000.0 else f'{a:,.0f}'
    return ('-' if x < 0 else '') + 'US$ ' + s

def pruebas_negocio(info: dict, fin: dict, t: dict, r: dict):
    n, v, m = (r['negocio'], r['valor'], r['margen_analistas'])
    out = []
    ing = [x for x in fin.get('ingresos', []) if x]
    if len(ing) >= 2:
        g = (ing[0] / ing[1] - 1) * 100
        det = f'Ingresos del último año {g:+.0f}% frente al anterior'
        if len(ing) >= 3:
            det += f' (y {(ing[1] / ing[2] - 1) * 100:+.0f}% el año previo)'
        est = OK if g >= n['crecimiento_ingresos_min_pct'] else NO
    elif _num(info.get('revenueGrowth')) is not None:
        g = _num(info['revenueGrowth']) * 100
        det, est = (f'Ingresos {g:+.0f}% frente al mismo período del año anterior', OK if g >= n['crecimiento_ingresos_min_pct'] else NO)
    else:
        det, est = ('Sin datos de ingresos', NV)
    out.append(dict(clave='ingresos', titulo='Los ingresos crecen', estado=est, detalle=det))
    mg, eps = (_num(info.get('profitMargins')), _num(info.get('trailingEps')))
    if mg is not None:
        est, det = (OK if mg > 0 else NO, f'Margen de ganancia {mg * 100:+.0f}% de lo que vende')
    elif eps is not None:
        est, det = (OK if eps > 0 else NO, f'Ganancia por acción {eps:+.2f}')
    else:
        est, det = (NV, 'Sin datos de ganancia')
    out.append(dict(clave='ganancia', titulo='Gana plata', estado=est, detalle=det))
    act, pas = (fin.get('activos'), fin.get('pasivos'))
    bv = _num(info.get('bookValue'))
    debt0, ebitda0, fcf0 = (_num(info.get('totalDebt')), _num(info.get('ebitda')), _num(info.get('freeCashflow')))
    sostiene = fcf0 is not None and fcf0 > 0 and (debt0 is not None) and ebitda0 and (ebitda0 > 0) and (debt0 / ebitda0 <= n['deuda_ebitda_max'])
    if act is not None and pas is not None:
        est, det = (OK if act > pas else NO, f'Tiene {_fmt_usd(act)} y debe {_fmt_usd(pas)}')
        if act <= pas and sostiene:
            est, det = (NV, det + ': debe más de lo que tiene, pero genera caja y paga su deuda (suele pasar cuando recompra sus acciones)')
    elif bv is not None:
        est, det = (OK if bv > 0 else NO, 'Patrimonio por acción ' + ('positivo' if bv > 0 else 'negativo') + f' ({bv:+.2f})')
    else:
        est, det = (NV, 'Sin datos de activos y pasivos')
    out.append(dict(clave='activos', titulo='Tiene más activos que pasivos', estado=est, detalle=det))
    debt, ebitda, fcf = (_num(info.get('totalDebt')), _num(info.get('ebitda')), _num(info.get('freeCashflow')))
    ocf = _num(info.get('operatingCashflow'))
    de = debt / ebitda if debt is not None and ebitda and (ebitda > 0) else None
    invierte = fcf is not None and fcf < 0 and (ocf is not None) and (ocf > 0)
    partes = []
    if fcf is not None:
        partes.append('genera caja libre' if fcf > 0 else 'su operación genera caja, pero hoy invierte más de lo que genera' if invierte else 'gasta más caja de la que genera')
    if de is not None:
        partes.append(f'pagaría su deuda con {de:.1f} años de ganancia operativa')
    quema = fcf is not None and fcf < 0 and (not invierte)
    grave = quema or (de is not None and de > 1.5 * n['deuda_ebitda_max'])
    if not partes:
        est, det = (NV, 'Sin datos de deuda ni de caja')
    elif quema or (de is not None and de > n['deuda_ebitda_max']):
        est, det = (NO, '; '.join(partes))
    elif fcf is not None and fcf > 0 or (invierte and de is not None):
        est, det = (OK, '; '.join(partes))
    else:
        est, det = (NV, '; '.join(partes))
    out.append(dict(clave='deuda', titulo='No vive de deuda', estado=est, detalle=det, grave=est == NO and grave))
    pe, pe_act = (_num(info.get('forwardPE')), _num(info.get('trailingPE')))
    barata = False
    if pe is None or pe <= 0:
        est, det = (NV, 'P/E proyectado no disponible')
    elif pe < v['pe_dudoso']:
        est, det = (NV, f'P/E proyectado {pe:.1f}: sospechosamente bajo, no se usa')
    else:
        barata = pe <= v['pe_mercado']
        est = OK if pe <= v['pe_cara'] else NO
        det = f"P/E proyectado {pe:.1f} contra {v['pe_mercado']:g} del mercado ({('barata' if barata else 'razonable' if pe <= v['pe_cara'] else 'cara')})"
        if pe_act and pe_act > 0:
            det += f'; P/E actual {pe_act:.1f}' + (': se espera que las ganancias crezcan' if pe < pe_act else '')
    out.append(dict(clave='precio', titulo='El precio es razonable', estado=est, detalle=det))
    tp, na = (_num(info.get('targetMeanPrice')), _num(info.get('numberOfAnalystOpinions')))
    if tp is None or na is None or na < m['analistas_minimos']:
        est, det = (NV, 'Pocos analistas o sin precio objetivo')
    else:
        up = (tp / t['px'] - 1) * 100
        est, det = (OK if up >= m['upside_min_pct'] else NO, f'Precio objetivo US$ {tp:,.0f} ({up:+.0f}% frente a hoy), {na:.0f} analistas')
    out.append(dict(clave='margen', titulo='Los analistas ven margen de subida', estado=est, detalle=det))
    return (out, barata)

def senales_precio(t: dict, r: dict) -> list[dict]:
    p = r['precio']
    px, ma50, ma200, rsi = (t['px'], t['ma50'], t['ma200'], t['rsi'])
    out = []
    act = rsi is not None and rsi <= p['rsi_sobrevendida']
    out.append(dict(clave='sobrevendida', nombre='Sobrevendida', activa=act, detalle=f'RSI {rsi:.0f}: bajó demasiado rápido' if act else f'RSI {rsi:.0f}: no está sobrevendida' if rsi is not None else 'RSI no disponible'))
    act = px > t['max60'] and (t['vol_ratio'] or 0) >= p['volumen_ruptura']
    out.append(dict(clave='ruptura', nombre='Ruptura de máximo', activa=act, detalle=f"Superó su máximo de 3 meses (US$ {t['max60']:,.2f}) con volumen {t['vol_ratio']:.1f}x" if act else f"Máximo de 3 meses: US$ {t['max60']:,.2f}; hoy cierra US$ {px:,.2f}" + (f", volumen {t['vol_ratio']:.1f}x" if t['vol_ratio'] else '')))
    e = t['estructura']
    out.append(dict(clave='estructura', nombre='Cambio de estructura', activa=bool(e), detalle=f"Superó su último máximo relativo (US$ {e['nivel']:,.2f}) hace {e['ruedas']} ruedas, después de venir bajando" if e else 'No cambió la estructura en las últimas ruedas'))
    act = bool(ma50 and ma200 and (px >= ma200) and (abs(px / ma50 - 1) * 100 <= p['zona_pct']) and (px > t['prev']))
    out.append(dict(clave='retroceso', nombre='Retroceso a soporte', activa=act, detalle=f'Tendencia alcista, cerca de su media de 50 días (US$ {ma50:,.2f}) y rebotando' if act else 'No está rebotando sobre su media de 50 días en una tendencia alcista'))
    return out

def tendencia(t: dict) -> tuple[str, str]:
    ma200 = t['ma200']
    if ma200 is None:
        return (NV, 'Menos de 200 días de historia')
    d = (t['px'] / ma200 - 1) * 100
    return (OK if d >= 0 else NO, f"{('Sobre' if d >= 0 else 'Bajo')} su media de 200 días ({d:+.1f}%)")

def ganar_perder(t: dict, info: dict) -> dict:
    px = t['px']
    tp = _num(info.get('targetMeanPrice'))
    stop = t['min20']
    if stop >= px * 0.995:
        stop = px - 2 * t['atr']
    return {'objetivo': tp, 'ganar': (tp / px - 1) * 100 if tp else None, 'stop': stop, 'perder': (stop / px - 1) * 100}

def frenos(t: dict, gp: dict, dias_reporte, dias_evento, r: dict) -> list[str]:
    f = r['frenos']
    out = []
    if dias_reporte is not None and dias_reporte <= f['dias_sin_entrar']:
        out.append(f'presenta resultados en {dias_reporte} días (los precios suelen dar saltos)')
    if dias_evento is not None and dias_evento <= f['dias_sin_entrar']:
        out.append(f'hay un evento en {dias_evento} días')
    if t['rsi'] is not None and t['rsi'] >= f['rsi_freno']:
        out.append(f"subió demasiado rápido (RSI {t['rsi']:.0f})")
    if gp['ganar'] is None or gp['ganar'] < f['ganar_vs_perder_min'] * abs(gp['perder']):
        g = 'sin precio objetivo' if gp['ganar'] is None else f"ganar hasta {gp['ganar']:+.0f}% no llega a {f['ganar_vs_perder_min']:g} veces perder hasta {gp['perder']:.0f}%"
        out.append('margen chico: ' + g)
    return out

def calidad(info: dict, q: dict, r: dict) -> dict:
    c = r['calidad']
    banco = info.get('sector') == 'Financial Services'
    ni, ocf = (_num(info.get('netIncomeToCommon')), _num(info.get('operatingCashflow')))
    ni4, nr4 = (_num(q.get('ni4')), _num(q.get('norm4')))
    papel = (ni4 - nr4) / ni4 * 100 if ni4 and ni4 > 0 and (nr4 is not None) else None
    conv = ocf / ni * 100 if not banco and ocf is not None and ni and (ni > 0) else None
    o4, k4 = (_num(q.get('ocf4')), _num(q.get('capex4')))
    libre = o4 + k4 if o4 is not None and k4 is not None else None
    pe_rep, pe_fwd = (_num(info.get('trailingPE')), _num(info.get('forwardPE')))
    pe_norm = pe_rep * ni4 / nr4 if papel is not None and pe_rep and (pe_rep > 0) and nr4 and (nr4 > 0) else None
    caja, deuda = (_num(info.get('totalCash')), _num(info.get('totalDebt')))
    b0, b90 = (_num(q.get('bpa_hoy')), _num(q.get('bpa_90d')))
    alertas = []
    if ni is not None and ni <= 0:
        alertas.append('pierde plata: el PER no se puede interpretar')
    if papel is not None and papel > c['papel_max_pct']:
        alertas.append(f'el {papel:.0f}% de su ganancia de 12 meses es en papel (revalorizaciones o partidas que no se repiten)')
    if conv is not None and conv < c['conversion_min_pct']:
        alertas.append(f'solo el {conv:.0f}% de su ganancia le entra como efectivo')
    return {'sector': info.get('sector'), 'banco': banco, 'papel': papel, 'conversion': conv, 'libre': libre, 'capex': -k4 if k4 is not None else None, 'hasta': q.get('hasta'), 'ni': ni, 'ocf': ocf, 'pe_rep': pe_rep, 'pe_norm': pe_norm, 'pe_fwd': pe_fwd, 'pe_mercado': r['valor']['pe_mercado'], 'caja': None if banco else caja, 'deuda': None if banco else deuda, 'liquidez': None if banco else _num(info.get('currentRatio')), 'bpa_rep': _num(info.get('trailingEps')), 'bpa_fut': q.get('bpa_fut') or {}, 'revision': (b0 / b90 - 1) * 100 if b0 and b90 and (b90 > 0) else None, 'alertas': alertas}

def vs_rubro(pe: float | None, mediana: float | None, minimo: float=0) -> tuple[float, str] | None:
    if pe is None or mediana is None or pe <= 0 or (mediana <= 0):
        return None
    if pe < minimo:
        return None
    d = (pe / mediana - 1) * 100
    if d <= -10:
        return (d, f'{-d:.0f}% más barata que su rubro')
    if d >= 10:
        return (d, f'{d:.0f}% más cara que su rubro')
    return (d, 'en línea con su rubro')

def escenarios(bpa: dict, multiplo: float, px: float) -> list[dict]:
    out = []
    for nom, k in (('Analista más bajo', 'bajo'), ('Promedio', 'medio'), ('Analista más alto', 'alto')):
        b = _num(bpa.get(k))
        if b is not None and b > 0 and px:
            v = b * multiplo
            out.append({'escenario': nom, 'bpa': b, 'valor': v, 'vs_hoy': (v / px - 1) * 100})
    return out

def evaluar(t: dict, info: dict, fin: dict, dias_reporte, dias_evento, r: dict, cal: dict | None=None) -> dict:
    pruebas, barata = pruebas_negocio(info, fin, t, r)
    if barata and cal and cal['alertas']:
        barata = False
        for p in pruebas:
            if p['clave'] == 'precio':
                p['detalle'] += '; no cuenta como barata porque ' + ' y '.join(cal['alertas'])
    senales = senales_precio(t, r)
    activas = [s for s in senales if s['activa']]
    gp = ganar_perder(t, info)
    fr = frenos(t, gp, dias_reporte, dias_evento, r)
    est = {p['clave']: p['estado'] for p in pruebas}
    n_ok = sum((p['estado'] == OK for p in pruebas))
    falla_critica = [p['titulo'] for p in pruebas if p['clave'] in ('activos', 'deuda') and p['estado'] == NO]
    sano = n_ok >= r['negocio']['pruebas_minimas'] and (not falla_critica)
    tend = tendencia(t)
    fund_ok = sano and est.get('precio') != NO and (barata or est.get('margen') == OK)
    if not sano:
        fallan = [p['titulo'].lower() for p in pruebas if p['estado'] == NO]
        fund_txt = f'el negocio es débil: pasa {n_ok} de 6 pruebas' + (f" (no cumple: {', '.join(fallan)})" if fallan else '')
    elif fund_ok:
        fund_txt = 'el negocio es sano' + (' y está barata' if barata else ' y los analistas ven margen de suba')
    elif est.get('precio') == NO:
        fund_txt = 'el negocio es sano pero está cara'
    else:
        fund_txt = 'el negocio es sano pero no está barata ni los analistas ven margen de suba'
    giro = [s for s in activas if s['clave'] in ('estructura', 'ruptura')]
    tec_ok = bool(activas) and (tend[0] != NO or bool(giro))
    if tec_ok:
        tec_txt = 'hay señal de precio: ' + ', '.join((s['nombre'].lower() for s in activas))
    elif tend[0] == NO and activas:
        tec_txt = 'hay una señal de rebote, pero la tendencia de largo plazo sigue bajista y todavía no giró'
    elif tend[0] == NO:
        tec_txt = 'la tendencia sigue bajista (bajo su media de 200 días) y no hay ruptura ni cambio de estructura'
    else:
        tec_txt = 'todavía no hay señal de entrada en el precio'
    if fund_ok and tec_ok:
        if fr:
            ver, motivo = ('ESPERAR', 'Fundamental y técnico listos, pero la frenan: ' + '; '.join(fr))
        else:
            ver, motivo = ('OPORTUNIDAD', f'Los dos aspectos coinciden: {fund_txt}, y {tec_txt}')
    elif fund_ok:
        ver, motivo = ('ESPERA TECNICA', f'Oportunidad a la espera del análisis técnico: {fund_txt}, pero {tec_txt}')
    elif tec_ok:
        ver, motivo = ('ESPERA FUNDAMENTAL', f'Señal técnica sin respaldo del negocio: {tec_txt}, pero {fund_txt}')
    elif sano:
        ver, motivo = ('ESPERAR', f"Negocio sano, pero sin motivo para entrar: {fund_txt.replace('el negocio es sano pero ', '')}; {tec_txt}")
    else:
        ver, motivo = ('NO ENTRAR', f'Negocio débil: pasa {n_ok} de 6 pruebas' + (f" (no cumple: {', '.join((p['titulo'].lower() for p in pruebas if p['estado'] == NO))})" if any((p['estado'] == NO for p in pruebas)) else ''))
    tipo = ('valor y momento' if barata and activas else 'valor' if barata else 'momento' if activas else None) if sano else None
    sin_datos = not (info.get('marketCap') or info.get('longName') or fin)
    if sin_datos:
        ver, motivo, tipo = ('SIN DATOS', 'Yahoo no devolvió datos de la empresa y no hay una copia guardada: no se puede evaluar. Probá más tarde.', None)
    return {'sin_datos': sin_datos, 'veredicto': ver, 'motivo': motivo, 'tipo': tipo, 'n_ok': n_ok, 'pruebas': pruebas, 'senales': senales, 'activas': activas, 'gp': gp, 'frenos': fr, 'barata': barata, 'tendencia': tend, 'fund_ok': fund_ok, 'tec_ok': tec_ok, 'fund_txt': fund_txt, 'tec_txt': tec_txt, 'sano': sano}
SALUD = {'SANA': '🟢 Sana', 'VIGILAR': '🟠 Vigilar', 'DEBIL': '🔴 Débil', 'SIN': '⚪ Sin datos'}
NEGOCIO = ('ingresos', 'ganancia', 'activos', 'deuda')

def salud(ev: dict, cal: dict | None) -> tuple[str, str]:
    if ev.get('sin_datos'):
        return ('SIN', 'sin datos de la empresa: Yahoo no respondió y no hay copia guardada')
    est = {p['clave']: p['estado'] for p in ev['pruebas']}
    neg = [p for p in ev['pruebas'] if p['clave'] in NEGOCIO]
    fallan = [p for p in neg if p['estado'] == NO]
    pasa = sum((p['estado'] == OK for p in neg))
    if any((p['clave'] == 'ganancia' or p.get('grave') for p in fallan)) or len(fallan) >= 2:
        return ('DEBIL', f"negocio débil: no cumple {', '.join((p['titulo'].lower() for p in fallan))}")
    problemas = [f"no cumple «{p['titulo'].lower()}»" for p in fallan] + (list(cal['alertas']) if cal else [])
    if est.get('precio') == NO:
        problemas.append('está cara contra su ganancia esperada')
    if problemas:
        return ('VIGILAR', f'pasa {pasa} de 4 pruebas del negocio, pero ' + ' y '.join(problemas))
    return ('SANA', f'pasa {pasa} de 4 pruebas del negocio' + (', ganancia de calidad' if cal and cal['papel'] is not None else '') + (' y está barata' if ev['barata'] else ''))

def n_negocio(ev: dict) -> int:
    return sum((p['estado'] == OK for p in ev['pruebas'] if p['clave'] in NEGOCIO))

def altman_z(info: dict, fin: dict) -> float | None:
    a = fin.get('anual') or {}
    g = lambda k: (a.get(k) or [None])[0]
    ta, tl, mc = (g('activos_tot'), g('pasivos_tot'), _num(info.get('marketCap')))
    wc, re_, ebit, ve = (g('capital_trabajo'), g('ganancias_retenidas'), g('ebit'), g('ventas'))
    if info.get('sector') == 'Financial Services' or not ta or (not tl) or (None in (wc, re_, ebit, ve, mc)):
        return None
    return 1.2 * wc / ta + 1.4 * re_ / ta + 3.3 * ebit / ta + 0.6 * mc / tl + 1.0 * ve / ta

def piotroski_f(fin: dict) -> int | None:
    a = fin.get('anual') or {}

    def dos(k):
        v = a.get(k) or []
        return (v[0], v[1]) if len(v) >= 2 else (None, None)
    (ni, ni1), (ta, ta1), (ocf, _) = (dos('neta'), dos('activos_tot'), dos('caja_op'))
    (ld, ld1), (ca, ca1), (cl, cl1) = (dos('deuda_lp'), dos('activo_corr'), dos('pasivo_corr'))
    (sh, sh1), (gp, gp1), (ve, ve1) = (dos('acciones'), dos('bruto'), dos('ventas'))
    if None in (ni, ni1, ta, ta1, ocf):
        return None
    pts = [ni > 0, ocf > 0, ni / ta > ni1 / ta1, ocf > ni]
    pts.append(ld is not None and ld1 is not None and (ld / ta <= ld1 / ta1))
    pts.append(None not in (ca, ca1, cl, cl1) and cl and cl1 and (ca / cl > ca1 / cl1))
    pts.append(sh is not None and sh1 is not None and (sh <= sh1))
    pts.append(None not in (gp, gp1, ve, ve1) and ve and ve1 and (gp / ve > gp1 / ve1))
    pts.append(None not in (ve, ve1) and ve / ta > ve1 / ta1)
    return int(sum((bool(p) for p in pts)))

def contraste(clave_salud: str, info: dict, fin: dict) -> dict:
    rec = _num(info.get('recommendationMean'))
    z, f = (altman_z(info, fin), piotroski_f(fin))
    votos = {'analistas': 1 if rec is not None and rec <= 2.5 else -1 if rec is not None and rec >= 3.5 else 0, 'altman': 1 if z is not None and z > 2.99 else -1 if z is not None and z < 1.81 else 0, 'piotroski': 1 if f is not None and f >= 7 else -1 if f is not None and f <= 3 else 0}
    pos, neg = (sum((v > 0 for v in votos.values())), sum((v < 0 for v in votos.values())))
    choca = clave_salud == 'DEBIL' and pos >= 2 or (clave_salud == 'SANA' and neg >= 2)
    con_dato = sum((x is not None for x in (rec, z, f)))
    return {'rec': rec, 'rec_txt': info.get('recommendationKey'), 'z': z, 'f': f, 'votos': votos, 'contradice': choca, 'texto': '⚠ Revisar' if choca else '✅ Sin contradicción' if con_dato >= 2 else '- Pocos datos'}
