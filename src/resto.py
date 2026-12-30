from __future__ import annotations
import datetime as dt
import io
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
import pandas as pd
RAIZ = Path(__file__).resolve().parents[1]
FOTOS = RAIZ / 'data' / 'fotos_cuenta2'
BARRERAS = RAIZ / 'data' / 'estructurados_barreras.csv'
FECHAS = RAIZ / 'data' / 'estructurados_fechas.csv'
Q = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
NECESARIAS = ['Security ID', 'CUSIP', 'Description', 'Asset Classification', 'Sub-Asset Classification', 'Quantity', 'Price', 'Market Value', 'Gain/Loss $', 'Accrued Interest', 'Maturity Date', 'Coupon Rate']
ORDEN = ['Acciones', 'Opciones vendidas', 'Estructurados', 'Bonos', 'Fondos', 'ETF', 'Oro y bitcoin', 'Efectivo']
LADO_ACCIONES = ('Acciones', 'Opciones vendidas')
NOMBRES = {'ALPHABET': 'GOOGL', 'AMAZON': 'AMZN', 'APPLE': 'AAPL', 'NVIDIA': 'NVDA', 'MERCADOLIBRE': 'MELI'}
YAHOO = {'SPX': '^GSPC'}
LINEA = 70
CERCA = 15.0

def _texto(nodo) -> str:
    return ''.join((t.text or '' for t in nodo.iter(Q + 't')))

def _filas(contenido: bytes) -> list[dict]:
    z = zipfile.ZipFile(io.BytesIO(contenido))
    ss = []
    if 'xl/sharedStrings.xml' in z.namelist():
        ss = [_texto(s) for s in ET.fromstring(z.read('xl/sharedStrings.xml')).findall(Q + 'si')]
    out = []
    for r in ET.fromstring(z.read('xl/worksheets/sheet1.xml')).iter(Q + 'row'):
        d = {}
        for c in r.findall(Q + 'c'):
            v = c.find(Q + 'v')
            val = _texto(c) if v is None else ss[int(v.text)] if c.get('t') == 's' else v.text
            if val:
                d[re.match('[A-Z]+', c.get('r')).group()] = val
        out.append(d)
    return out

def _num(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0

def grupo(clase: str, sub: str, desc: str) -> str:
    if clase == 'Equities':
        return 'Acciones'
    if clase == 'Derivatives':
        return 'Opciones vendidas'
    if clase == 'Fixed Income':
        return 'Estructurados' if re.search('\\b(LNKD|LKD)\\b', desc) else 'Bonos'
    if clase == 'Investment Funds':
        return 'ETF' if 'Exchange-Traded' in sub else 'Fondos'
    if clase.startswith('Cash'):
        return 'Efectivo'
    raise ValueError(f'Tipo de activo nuevo, sin clasificar: {clase}')

def leer_holdings(contenido: bytes) -> tuple[str, pd.DataFrame]:
    try:
        filas = _filas(contenido)
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as e:
        raise ValueError('El archivo no es un Excel (.xlsx) de Holdings.') from e
    i = next((k for k, d in enumerate(filas) if 'Asset Classification' in d.values()), None)
    if i is None:
        raise ValueError('No encontré la tabla de tenencias. Bajá «Holdings» de Cuenta 2 en Excel.')
    col = {v: k for k, v in filas[i].items()}
    faltan = [c for c in NECESARIAS if c not in col]
    if faltan:
        raise ValueError(f"Al Excel le faltan columnas: {', '.join(faltan)}")
    previo = ' '.join((v for d in filas[:i] for v in d.values()))
    m = re.search('as of\\D*(\\d{2})/(\\d{2})/(\\d{4})', previo)
    if not m:
        raise ValueError('No encontré la fecha del archivo («Holdings as of»).')
    fecha = f'{m[3]}-{m[1]}-{m[2]}'
    res = []
    for d in filas[i + 1:]:
        x = {c: d.get(col[c], '') for c in NECESARIAS}
        valor, cantidad = (_num(x['Market Value']), _num(x['Quantity']))
        if not x['Description'] or (not valor and (not cantidad)):
            continue
        vto = _num(x['Maturity Date'])
        desc = re.sub('\\s+', ' ', x['Description']).strip()
        gr = grupo(x['Asset Classification'], x['Sub-Asset Classification'], desc)
        res.append({'fecha': fecha, 'grupo': gr, 'sid': x['Security ID'], 'id': x['Security ID'] if gr in ('Acciones', 'ETF', 'Opciones vendidas') else x['CUSIP'], 'descripcion': desc, 'cantidad': cantidad, 'precio': _num(x['Price']), 'valor': valor, 'resultado': _num(x['Gain/Loss $']), 'interes': _num(x['Accrued Interest']), 'cupon': _num(x['Coupon Rate']), 'vencimiento': (dt.date(1899, 12, 30) + dt.timedelta(days=int(vto))).isoformat() if vto else ''})
    t = pd.DataFrame(res)
    if t.empty:
        raise ValueError('El Excel no trae ninguna tenencia.')
    tot = re.search('Total Market Value\\D*?(-?)\\$([\\d,.]+)', previo)
    if tot:
        esperado = float(tot[2].replace(',', '')) * (-1 if tot[1] else 1)
        if abs(t['valor'].sum() - esperado) > max(200.0, abs(esperado) * 0.002):
            raise ValueError(f"La suma ({t['valor'].sum():,.0f}) no coincide con el total del archivo ({esperado:,.0f}). No guardé nada.")
    return (fecha, t)

def guardar_foto(contenido: bytes) -> str:
    fecha, t = leer_holdings(contenido)
    FOTOS.mkdir(parents=True, exist_ok=True)
    t.to_csv(FOTOS / f'{fecha}.csv', index=False, encoding='utf-8')
    return fecha

def leer_lotes(contenido: bytes) -> dict[str, dict]:
    try:
        filas = _filas(contenido)
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as e:
        raise ValueError('El archivo no es un Excel (.xlsx) de Cuenta 2.') from e
    i = next((k for k, d in enumerate(filas) if 'Opening Trade Date' in d.values()), None)
    if i is None:
        raise ValueError('No encontré las fechas de compra. El archivo es «Unrealized Gain/Loss».')
    col = {v: k for k, v in filas[i].items()}
    out: dict[str, dict] = {}
    for d in filas[i + 1:]:
        sid = d.get(col['Security'], '').strip()
        if not sid:
            continue
        x = out.setdefault(sid, {'cantidad': _num(d.get(col['Quantity'])), 'costo': _num(d.get(col['Total Cost'])), 'fecha': ''})
        n = _num(d.get(col['Opening Trade Date']))
        if n:
            f = (dt.date(1899, 12, 30) + dt.timedelta(days=int(n))).isoformat()
            x['fecha'] = min(f, x['fecha'] or f)
    return out

def es_lotes(contenido: bytes) -> bool:
    try:
        return any(('Opening Trade Date' in d.values() for d in _filas(contenido)[:40]))
    except (zipfile.BadZipFile, KeyError, ET.ParseError):
        return False

def armar_posiciones(crudo: pd.DataFrame, foto: pd.DataFrame, lotes: dict[str, dict]) -> tuple[pd.DataFrame, list[str]]:
    viejas = crudo[crudo['cuenta'] == 'Cuenta 2']
    cant_v = viejas.assign(q=viejas['cantidad'].astype(float)).groupby('ticker')['q'].sum().to_dict()
    nuevas, cambios = ([], [])
    for x in foto[foto['grupo'].isin(['Acciones', 'ETF'])].itertuples():
        lo = lotes.get(x.sid)
        if lo is None or abs(lo['cantidad'] - x.cantidad) > 1e-06:
            raise ValueError(f'{x.id}: la cantidad no coincide entre los dos archivos. Bajalos el mismo día. No cambié nada.')
        v = viejas[viejas['ticker'] == x.id]
        nuevas.append({'cuenta': 'Cuenta 2', 'ticker': x.id, 'nombre': v['nombre'].iloc[0] if len(v) else x.descripcion.title(), 'tipo': 'ETF' if x.grupo == 'ETF' else 'Acción', 'fecha_compra': lo['fecha'], 'cantidad': f'{x.cantidad:.10g}', 'costo_total_usd': f"{lo['costo']:.2f}", 'precio_compra': f"{lo['costo'] / x.cantidad:.2f}"})
        if x.id not in cant_v:
            cambios.append(f'{x.id}: entra con {x.cantidad:g}')
        elif abs(cant_v[x.id] - x.cantidad) > 1e-06:
            cambios.append(f'{x.id}: {cant_v[x.id]:g} → {x.cantidad:g}')
    cambios += [f'{t}: sale' for t in cant_v if t not in {n['ticker'] for n in nuevas}]
    return (pd.concat([crudo[crudo['cuenta'] != 'Cuenta 2'], pd.DataFrame(nuevas)], ignore_index=True), cambios)

def actualizar(holdings: bytes, perdidas: bytes, ruta_pos: Path) -> tuple[str, list[str]]:
    import editar as ed
    import movimientos as mv
    fecha, foto = leer_holdings(holdings)
    lotes = leer_lotes(perdidas)
    tabla, cambios = armar_posiciones(ed.leer_crudo(ruta_pos), foto, lotes)
    guardar_foto(holdings)
    fechas = cargar_fechas()
    for x in foto[foto['grupo'] == 'Estructurados'].itertuples():
        f, emision = (lotes.get(x.sid, {}).get('fecha'), ficha(x.descripcion)['emision'])
        if f and emision and (f <= emision):
            fechas[x.id] = f
    pd.DataFrame({'id': list(fechas), 'fecha_compra': list(fechas.values())}).to_csv(FECHAS, index=False)
    ahora = dt.datetime.now()
    respaldo = mv._respaldar(ruta_pos, ahora)
    tmp = ruta_pos.with_suffix('.tmp')
    tabla.to_csv(tmp, index=False)
    tmp.replace(ruta_pos)
    mv._anotar(ruta_pos, {'fecha': ahora.date().isoformat(), 'hora': f'{ahora:%H:%M}', 'op': 'actualización con Excel', 'ticker': 'papeles', 'cuenta': 'Cuenta 2', 'cantidad': str(int((tabla['cuenta'] == 'Cuenta 2').sum())), 'precio': '0', 'resultado_usd': '0', 'respaldo': respaldo.name, 'deshecho': '0'})
    return (fecha, cambios)

def fotos() -> dict[str, pd.DataFrame]:
    return {p.stem: pd.read_csv(p, dtype={'id': str, 'sid': str, 'vencimiento': str}).fillna({'vencimiento': ''}) for p in sorted(FOTOS.glob('????-??-??.csv'))}

def ficha(desc: str) -> dict:
    m = re.search('\\bLNKD\\s+(.*?)\\s+ISIN#', desc)
    subs = m[1].split() if m else [tk for nom, tk in NOMBRES.items() if re.search(f'\\b{nom}\\b', desc)]
    e = re.search('DTD (\\d{2})/(\\d{2})/(\\d{2})', desc)
    return {'subs': subs, 'estrella': 'ONE STAR' in desc, 'garantizado': '100% PPN' in desc, 'emision': f'20{e[3]}-{e[1]}-{e[2]}' if e else None, 'emisor': re.split(' (?:\\dY|SA LKD|STRUCTURED|B V)\\b', desc)[0].title()}

def evaluar(nominal: float, f: dict, ratios: dict, barrera: float, estricta: bool=False) -> dict:
    if f['garantizado']:
        return {'estado': 'Capital garantizado', 'decide': None, 'margen': None, 'pago': nominal}
    if not f['subs'] or any((ratios.get(s) is None for s in f['subs'])):
        return {'estado': 'Sin datos', 'decide': None, 'margen': None, 'pago': None}
    peor, mejor = (min(f['subs'], key=lambda s: ratios[s]), max(f['subs'], key=lambda s: ratios[s]))
    orden = sorted(f['subs'], key=lambda s: ratios[s])
    decide = orden[min(1, len(orden) - 1)] if f['estrella'] else peor
    margen = (1 - barrera / 100 / ratios[decide]) * 100
    paso = [s for s in f['subs'] if ratios[s] * 100 < barrera]
    salva = ratios[mejor] >= 1 if estricta else len(paso) < 2
    if paso and (not (f['estrella'] and salva)):
        return {'estado': 'Se ejecuta', 'decide': decide, 'margen': margen, 'pago': nominal * ratios[peor]}
    estado = 'Salvado por la estrella' if paso else 'Cerca de la línea' if margen < CERCA else 'Lejos de la línea'
    return {'estado': estado, 'decide': decide, 'margen': margen, 'pago': nominal}

def _lista(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ', '.join(xs[:-1]) + ' y ' + xs[-1]

def nombre(desc: str, cupon: float) -> str:
    n = re.split('\\s+(?:DTF\\s+)?(?:LNKD|LKD)\\b', desc)[0].strip()
    return f'{n} {cupon:g}%' if cupon else n

def regla(f: dict) -> str:
    n = len(f['subs'])
    if f['garantizado']:
        return 'Nunca: capital garantizado'
    if n == 1:
        return f"Que caiga {f['subs'][0]}"
    return (f'Que caigan 2 de las {n}' if n > 2 else 'Que caigan las 2') if f['estrella'] else f'Que caiga 1 de las {n}'

def motivo(ev: dict, paso: list[str], subs: list[str]) -> str:
    if ev['estado'] == 'Capital garantizado':
        return 'Al vencer devuelve el 100%'
    if ev['estado'] == 'Sin datos':
        return 'No pude traer los precios'
    verbo = 'cayó' if len(paso) == 1 else 'cayeron'
    if ev['estado'] == 'Se ejecuta':
        return f'{_lista(paso)} {verbo} debajo del piso'
    if paso:
        libres = [x for x in subs if x not in paso]
        return f'{_lista(paso)} {verbo}, pero {_lista(libres)} no'
    if ev['estado'] == 'Cerca de la línea':
        return f"A {ev['decide']} le falta caer {ev['margen']:.0f}%"
    return 'Ninguna llegó al piso' if len(subs) > 1 else 'No llegó al piso'

def cargar_barreras() -> dict[str, float]:
    if not BARRERAS.exists():
        return {}
    t = pd.read_csv(BARRERAS, dtype={'id': str})
    return {i: float(b) for i, b in zip(t['id'], t['barrera_pct']) if pd.notna(b)}

def cargar_fechas() -> dict[str, str]:
    if not FECHAS.exists():
        return {}
    t = pd.read_csv(FECHAS, dtype=str).dropna()
    return dict(zip(t['id'], t['fecha_compra']))

def guardar_barreras(b: dict[str, float]) -> None:
    tmp = BARRERAS.with_suffix('.tmp')
    pd.DataFrame({'id': list(b), 'barrera_pct': list(b.values())}).to_csv(tmp, index=False)
    tmp.replace(BARRERAS)

def estructurados(foto: pd.DataFrame, cierres: dict[str, pd.Series], supuesta: float, reales: dict[str, float], fechas: dict[str, str] | None=None, estricta: bool=False) -> pd.DataFrame:
    out = []
    for _, r in foto[foto['grupo'] == 'Estructurados'].iterrows():
        f = ficha(r['descripcion'])
        ini, hoy = ({}, {})
        inicio = (fechas or {}).get(r['id']) or f['emision']
        for s in f['subs']:
            c = cierres.get(s)
            if c is not None and inicio:
                antes = c[c.index <= pd.Timestamp(inicio)]
                if len(antes):
                    ini[s], hoy[s] = (float(antes.iloc[-1]), float(c.iloc[-1]))
        bar = reales.get(r['id'], supuesta)
        rat = {s: hoy[s] / ini[s] for s in ini}
        ev = evaluar(r['cantidad'], f, rat, bar, estricta)
        p = ev['decide']
        cada = '  '.join((f"{('🔴' if rat[s] * 100 < bar else '🟢')} {s} {(rat[s] - 1) * 100:+.0f}%" for s in sorted(rat, key=rat.get)))
        paso = [x for x in sorted(rat, key=rat.get) if rat[x] * 100 < bar]
        out.append({'id': r['id'], 'emisor': f['emisor'], 'nombre': nombre(r['descripcion'], r['cupon']), 'acciones': ', '.join(f['subs']), 'subs': f['subs'], 'estrella': f['estrella'], 'cada': cada, 'regla': regla(f), 'motivo': motivo(ev, paso, f['subs']), 'estado': ev['estado'], 'decide': p, 'inicio': ini.get(p), 'hoy': hoy.get(p), 'linea': ini[p] * bar / 100 if p else None, 'margen': ev['margen'], 'confirmada': r['id'] in reales, 'nominal': r['cantidad'], 'costo': r['valor'] - r['resultado'], 'valor': r['valor'], 'resultado': r['resultado'], 'pago': ev['pago'], 'vencimiento': r['vencimiento']})
    return pd.DataFrame(out)

def ajuste(e: pd.DataFrame) -> dict:
    x = e[e['pago'].notna() & (e['estado'] != 'Capital garantizado')]
    ok, mal = (x[x['estado'] != 'Se ejecuta'], x[x['estado'] == 'Se ejecuta'])
    return {'papel': float((ok['pago'] - ok['valor']).sum()), 'mal_ajuste': float((mal['pago'] - mal['valor']).sum()), 'mal_perdida': float((mal['pago'] - mal['costo']).sum()), 'n_ok': len(ok), 'n_mal': len(mal)}

def exposicion(e: pd.DataFrame) -> pd.DataFrame:
    x = e.explode('subs')
    return x.groupby('subs').agg(cuantos=('id', 'count'), nominal=('nominal', 'sum')).sort_values('nominal', ascending=False).reset_index()

def anterior(fechas: list[str], dias: int) -> str | None:
    ult = dt.date.fromisoformat(fechas[-1])
    cand = [f for f in fechas[:-1] if (ult - dt.date.fromisoformat(f)).days >= dias * 0.7]
    return min(cand, key=lambda f: abs((ult - dt.date.fromisoformat(f)).days - dias)) if cand else None

def comparar(a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    ga, gb = (t.groupby('grupo')[['valor', 'resultado']].sum() for t in (a, b))
    j = ga.join(gb, lsuffix='_antes', rsuffix='_ahora', how='outer').fillna(0.0)
    j['cambio_valor'] = j['valor_ahora'] - j['valor_antes']
    j['cambio_resultado'] = j['resultado_ahora'] - j['resultado_antes']
    return j.reindex([x for x in ORDEN if x in j.index]).rename_axis('grupo').reset_index()
