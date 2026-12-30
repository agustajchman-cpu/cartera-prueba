from __future__ import annotations
import math
import pandas as pd
INDICADORES: list[dict] = [{'clave': 'VIX', 'ticker': '^VIX', 'nombre': 'VIX (miedo en acciones)', 'grupo': 'Miedo', 'tipo': 'nivel', 'rol': '', 'sube': 'Más miedo: los inversores pagan caro por protegerse de caídas.', 'baja': 'Más calma en la bolsa.'}, {'clave': 'MOVE', 'ticker': '^MOVE', 'nombre': 'MOVE (miedo en bonos)', 'grupo': 'Miedo', 'tipo': 'nivel', 'rol': '', 'sube': 'Los bonos se mueven bruscamente: incertidumbre con las tasas.', 'baja': 'Las tasas se mueven con calma.'}, {'clave': 'US10Y', 'ticker': '^TNX', 'nombre': 'Tasa a 10 años (US10Y)', 'grupo': 'Tasas', 'tipo': 'tasa', 'rol': '', 'sube': 'Los bonos bajan de precio. Pedir prestado sale más caro y suele pesar sobre las acciones de crecimiento.', 'baja': 'Los bonos suben de precio: suele ser plata que busca refugio, o que se esperan bajas de tasas.'}, {'clave': 'US3M', 'ticker': '^IRX', 'nombre': 'Tasa a 3 meses', 'grupo': 'Tasas', 'tipo': 'tasa', 'rol': '', 'sube': 'El mercado espera tasas altas de la Reserva Federal por más tiempo.', 'baja': 'El mercado espera que la Reserva Federal baje las tasas.'}, {'clave': 'DXY', 'ticker': 'DX-Y.NYB', 'nombre': 'Dólar contra el mundo (DXY)', 'grupo': 'Dólar', 'tipo': 'precio', 'rol': 'refugio', 'sube': 'El dólar se fortalece: suele bajar el oro, las materias primas y los emergentes.', 'baja': 'El dólar se debilita: suele ayudar al oro, a las materias primas y a los emergentes.'}, {'clave': 'USDJPY', 'ticker': 'USDJPY=X', 'nombre': 'Dólar contra yen', 'grupo': 'Dólar', 'tipo': 'precio', 'rol': '', 'sube': 'El yen se debilita: muchos se endeudan barato en yenes para invertir en otros lados.', 'baja': 'El yen se fortalece: si es de golpe, puede ser que desarmen esas apuestas y vendan de todo a la vez.'}, {'clave': 'Efectivo', 'ticker': 'SGOV', 'nombre': 'Efectivo (letras del Tesoro, SGOV)', 'grupo': 'Refugios', 'tipo': 'precio', 'rol': 'refugio', 'sube': 'Sube siempre un poquito (cobra la tasa). Si le gana a todo, la plata se está quedando líquida.', 'baja': 'Casi nunca baja.'}, {'clave': 'Bonos 7-10', 'ticker': 'IEF', 'nombre': 'Bonos del Tesoro 7-10 años (IEF)', 'grupo': 'Refugios', 'tipo': 'precio', 'rol': 'refugio', 'sube': 'Compran bonos del Tesoro: buscan seguridad.', 'baja': 'Venden bonos: suben las tasas.'}, {'clave': 'Bonos largos', 'ticker': 'TLT', 'nombre': 'Bonos del Tesoro 20+ años (TLT)', 'grupo': 'Refugios', 'tipo': 'precio', 'rol': 'refugio', 'sube': 'Compran bonos largos: buscan seguridad o esperan bajas de tasas.', 'baja': 'Venden bonos largos: miedo a la inflación o a las tasas altas.'}, {'clave': 'Oro', 'ticker': 'GC=F', 'nombre': 'Oro', 'grupo': 'Refugios', 'tipo': 'precio', 'rol': 'refugio', 'sube': 'Buscan protección contra crisis, inflación o un dólar débil.', 'baja': 'Menos miedo, o venden oro para cubrir pérdidas en otro lado.'}, {'clave': 'Consumo básico', 'ticker': 'XLP', 'nombre': 'Consumo básico (XLP)', 'grupo': 'Refugios', 'tipo': 'precio', 'rol': 'refugio', 'sube': 'Dentro de la bolsa, se refugian en empresas que venden lo de todos los días.', 'baja': 'Salen de lo defensivo.'}, {'clave': 'Servicios públicos', 'ticker': 'XLU', 'nombre': 'Servicios públicos (XLU)', 'grupo': 'Refugios', 'tipo': 'precio', 'rol': 'refugio', 'sube': 'Refugio dentro de la bolsa: luz, gas, agua.', 'baja': 'Salen de lo defensivo.'}, {'clave': 'Salud', 'ticker': 'XLV', 'nombre': 'Salud (XLV)', 'grupo': 'Refugios', 'tipo': 'precio', 'rol': 'refugio', 'sube': 'Refugio dentro de la bolsa: la gente se cura igual en una crisis.', 'baja': 'Salen de lo defensivo.'}, {'clave': 'S&P 500', 'ticker': 'SPY', 'nombre': 'S&P 500 (SPY)', 'grupo': 'Riesgo', 'tipo': 'precio', 'rol': 'riesgo', 'sube': 'La bolsa de EE.UU. en general sube.', 'baja': 'La bolsa de EE.UU. en general baja.'}, {'clave': 'Nasdaq', 'ticker': 'QQQ', 'nombre': 'Nasdaq 100 (QQQ)', 'grupo': 'Riesgo', 'tipo': 'precio', 'rol': 'riesgo', 'sube': 'Entra plata a tecnología y crecimiento.', 'baja': 'Sale plata de tecnología y crecimiento.'}, {'clave': 'Empresas chicas', 'ticker': 'IWM', 'nombre': 'Empresas chicas (IWM, Russell 2000)', 'grupo': 'Riesgo', 'tipo': 'precio', 'rol': 'riesgo', 'sube': 'Hay confianza en la economía: se animan a lo más riesgoso.', 'baja': 'Desconfían de la economía: las chicas sufren más con tasas altas.'}, {'clave': 'S&P igual peso', 'ticker': 'RSP', 'nombre': 'S&P 500 igual peso (RSP)', 'grupo': 'Riesgo', 'tipo': 'precio', 'rol': 'riesgo', 'sube': 'Suben muchas empresas, no solo las gigantes.', 'baja': 'Bajan muchas empresas, no solo las gigantes.'}, {'clave': 'Emergentes', 'ticker': 'EEM', 'nombre': 'Países emergentes (EEM)', 'grupo': 'Riesgo', 'tipo': 'precio', 'rol': 'riesgo', 'sube': 'La plata se anima a salir de EE.UU. hacia países más riesgosos.', 'baja': 'La plata vuelve a casa: sale de los emergentes.'}, {'clave': 'Bonos basura', 'ticker': 'HYG', 'nombre': 'Bonos de empresas riesgosas (HYG)', 'grupo': 'Riesgo', 'tipo': 'precio', 'rol': 'riesgo', 'sube': 'Prestan sin miedo a empresas endeudadas: confianza.', 'baja': 'Miedo a que las empresas no paguen. Suele avisar antes que la bolsa.'}, {'clave': 'Bitcoin', 'ticker': 'BTC-USD', 'nombre': 'Bitcoin', 'grupo': 'Riesgo', 'tipo': 'precio', 'rol': 'riesgo', 'sube': 'Hay apetito por lo especulativo.', 'baja': 'Sale plata de lo especulativo.'}, {'clave': 'WTI', 'ticker': 'CL=F', 'nombre': 'Petróleo WTI', 'grupo': 'Materias primas', 'tipo': 'precio', 'rol': 'riesgo', 'sube': 'Más demanda o problemas de oferta. Si sube mucho, empuja la inflación.', 'baja': 'Se espera menos actividad económica o sobra petróleo.'}, {'clave': 'Cobre', 'ticker': 'HG=F', 'nombre': 'Cobre', 'grupo': 'Materias primas', 'tipo': 'precio', 'rol': 'riesgo', 'sube': 'Se espera que la economía crezca (el cobre se usa en todo).', 'baja': 'Se espera que la economía se enfríe.'}, {'clave': 'Plata', 'ticker': 'SI=F', 'nombre': 'Plata (metal)', 'grupo': 'Materias primas', 'tipo': 'precio', 'rol': 'riesgo', 'sube': 'Mitad refugio, mitad industria: acompaña al oro y a la economía.', 'baja': 'Mitad refugio, mitad industria: acompaña al oro y a la economía.'}, {'clave': 'Tecnología', 'ticker': 'XLK', 'nombre': 'Tecnología (XLK)', 'grupo': 'Sectores', 'tipo': 'precio', 'rol': 'riesgo', 'sube': '', 'baja': ''}, {'clave': 'Consumo discrecional', 'ticker': 'XLY', 'nombre': 'Consumo discrecional (XLY)', 'grupo': 'Sectores', 'tipo': 'precio', 'rol': 'riesgo', 'sube': '', 'baja': ''}, {'clave': 'Finanzas', 'ticker': 'XLF', 'nombre': 'Finanzas (XLF)', 'grupo': 'Sectores', 'tipo': 'precio', 'rol': 'riesgo', 'sube': '', 'baja': ''}, {'clave': 'Energía', 'ticker': 'XLE', 'nombre': 'Energía (XLE)', 'grupo': 'Sectores', 'tipo': 'precio', 'rol': 'riesgo', 'sube': '', 'baja': ''}, {'clave': 'Industria', 'ticker': 'XLI', 'nombre': 'Industria (XLI)', 'grupo': 'Sectores', 'tipo': 'precio', 'rol': 'riesgo', 'sube': '', 'baja': ''}]
POR_CLAVE = {i['clave']: i for i in INDICADORES}
GRUPOS = ['Miedo', 'Tasas', 'Dólar', 'Refugios', 'Riesgo', 'Materias primas', 'Sectores']
VENTANAS = {'d1': 1, 's1': 5, 'm1': 21, 'm3': 63, 'a1': 252}
REGLAS_DEF = {'vix': [20.0, 30.0], 'move': [110.0, 140.0], 'caida': [5.0, 10.0, 20.0], 'dias_lectura': 21, 'dias_maximo': 252, 'puntaje_claro': 2, 'dolar_fuerte_pct': 1.0}

def tickers() -> list[str]:
    return [i['ticker'] for i in INDICADORES]

def traer(periodo: str='2y') -> dict[str, pd.Series]:
    import alertas as al
    crudo = al.traer_cierres(tickers(), periodo)
    return alinear({i['clave']: crudo[i['ticker']] for i in INDICADORES if i['ticker'] in crudo})

def alinear(c: dict[str, pd.Series], dias_max_atraso: int=5) -> dict[str, pd.Series]:
    ref = c.get('S&P 500')
    if ref is None or ref.empty:
        return c
    fin = ref.index[-1]
    out = {}
    for k, s in c.items():
        s = s[s.index <= fin]
        if not s.empty and (fin - s.index[-1]).days <= dias_max_atraso:
            out[k] = s
    return out

def reglas(r: dict | None) -> dict:
    return {**REGLAS_DEF, **((r or {}).get('macro') or {})}

def _ok(x) -> bool:
    return x is not None and (not (isinstance(x, float) and math.isnan(x)))

def cambio(s: pd.Series, n: int, tipo: str) -> float:
    if s is None or len(s) < 2:
        return float('nan')
    b = float(s.iloc[-1])
    if n <= 1:
        a = float(s.iloc[-2])
    else:
        antes = s[s.index <= s.index[-1] - pd.Timedelta(days=round(n * 365 / 252))]
        if antes.empty:
            return float('nan')
        a = float(antes.iloc[-1])
    return b - a if tipo in ('tasa', 'nivel') else (b / a - 1) * 100

def tabla(c: dict[str, pd.Series]) -> pd.DataFrame:
    filas = []
    for i in INDICADORES:
        s = c.get(i['clave'])
        if s is None or s.empty:
            continue
        f = {'clave': i['clave'], 'nombre': i['nombre'], 'grupo': i['grupo'], 'tipo': i['tipo'], 'rol': i['rol'], 'valor': float(s.iloc[-1]), 'fecha': s.index[-1]}
        f.update({k: cambio(s, n, i['tipo']) for k, n in VENTANAS.items()})
        filas.append(f)
    return pd.DataFrame(filas)

def caida_bolsa(c: dict[str, pd.Series], r: dict) -> dict | None:
    s = c.get('S&P 500')
    if s is None or len(s) < 30:
        return None
    v = s.iloc[-int(r['dias_maximo']):]
    fmax = v.idxmax()
    dd = (float(v.iloc[-1]) / float(v.max()) - 1) * 100
    c1, c2, c3 = r['caida']
    estado = 'mercado bajista' if dd <= -c3 else 'corrección' if dd <= -c2 else 'retroceso' if dd <= -c1 else 'cerca de máximos'
    return {'dd': dd, 'fecha_max': fmax, 'estado': estado, 'ruedas': int((v.index > fmax).sum())}

def flujo(c: dict[str, pd.Series], desde: pd.Timestamp | None=None, n: int | None=None) -> pd.DataFrame:
    filas = []
    for i in INDICADORES:
        if not i['rol'] or i['clave'] not in c:
            continue
        s = c[i['clave']]
        if desde is not None:
            base = s[s.index <= desde]
            if base.empty:
                continue
            ret = (float(s.iloc[-1]) / float(base.iloc[-1]) - 1) * 100
        else:
            ret = cambio(s, n or 21, 'precio')
        if _ok(ret):
            filas.append({'clave': i['clave'], 'nombre': i['nombre'], 'rol': i['rol'], 'grupo': i['grupo'], 'ret': ret})
    return pd.DataFrame(filas).sort_values('ret', ascending=False).reset_index(drop=True) if filas else pd.DataFrame()

def _v(c, clave):
    s = c.get(clave)
    return float(s.iloc[-1]) if s is not None and len(s) else float('nan')

def lectura(c: dict[str, pd.Series], r_toml: dict | None=None) -> dict:
    r = reglas(r_toml)
    n = int(r['dias_lectura'])
    ch = {k: cambio(c.get(k), n, POR_CLAVE[k]['tipo']) for k in POR_CLAVE if k in c}
    miedo, calma, motivos = (0, 0, [])

    def m(lado, txt, peso=1):
        nonlocal miedo, calma
        if lado == 'miedo':
            miedo += peso
        else:
            calma += peso
        motivos.append((lado, txt))
    vix = _v(c, 'VIX')
    if _ok(vix):
        if vix >= r['vix'][1]:
            m('miedo', f"VIX en {vix:.0f}: miedo alto (desde {r['vix'][1]:g} se considera pánico).", 2)
        elif vix >= r['vix'][0]:
            m('miedo', f"VIX en {vix:.0f}: tensión (normal es menos de {r['vix'][0]:g}).")
        else:
            m('calma', f'VIX en {vix:.0f}: calma.')
    mv = _v(c, 'MOVE')
    if _ok(mv) and mv >= r['move'][0]:
        m('miedo', f'MOVE en {mv:.0f}: los bonos están nerviosos.')
    cb = caida_bolsa(c, r)
    if cb and cb['dd'] <= -r['caida'][0]:
        m('miedo', f"S&P 500 a {cb['dd']:.1f}% de su máximo del {cb['fecha_max']:%d-%m}: {cb['estado']}.", 2 if cb['dd'] <= -r['caida'][1] else 1)
    elif cb:
        m('calma', f"S&P 500 cerca de su máximo ({cb['dd']:.1f}%).")
    if _ok(ch.get('Bonos basura')):
        if ch['Bonos basura'] <= -1:
            m('miedo', f"Bonos de empresas riesgosas {ch['Bonos basura']:+.1f}% en el mes: miedo a que no paguen.")
        elif ch['Bonos basura'] >= 0.5:
            m('calma', f"Bonos de empresas riesgosas {ch['Bonos basura']:+.1f}% en el mes: hay confianza en el crédito.")
    if _ok(ch.get('Empresas chicas')) and _ok(ch.get('S&P 500')):
        dif = ch['Empresas chicas'] - ch['S&P 500']
        if dif <= -2:
            m('miedo', f'Las empresas chicas rinden {dif:.1f} puntos menos que el S&P 500 en el mes.')
        elif dif >= 2:
            m('calma', f'Las empresas chicas rinden {dif:+.1f} puntos más que el S&P 500 en el mes: se animan al riesgo.')
    if _ok(ch.get('Cobre')):
        if ch['Cobre'] <= -4:
            m('miedo', f"Cobre {ch['Cobre']:+.1f}% en el mes: se espera menos actividad económica.")
        elif ch['Cobre'] >= 4:
            m('calma', f"Cobre {ch['Cobre']:+.1f}% en el mes: se espera más actividad.")
    if _ok(ch.get('Bitcoin')) and abs(ch['Bitcoin']) >= 10:
        m('miedo' if ch['Bitcoin'] < 0 else 'calma', f"Bitcoin {ch['Bitcoin']:+.0f}% en el mes: {('sale' if ch['Bitcoin'] < 0 else 'entra')} plata de lo especulativo.")
    if _ok(ch.get('S&P 500')):
        if ch['S&P 500'] >= 2:
            m('calma', f"S&P 500 {ch['S&P 500']:+.1f}% en el mes.")
        elif ch['S&P 500'] <= -2:
            m('miedo', f"S&P 500 {ch['S&P 500']:+.1f}% en el mes.")
    pc = int(r['puntaje_claro'])
    neto = calma - miedo
    veredicto = 'Apetito por riesgo' if neto >= pc else 'Huida a refugio' if neto <= -pc else 'Mixto'
    desde = cb['fecha_max'] if cb and cb['dd'] <= -r['caida'][0] else None
    fl = flujo(c, desde=desde, n=n)
    ventana = f"desde el máximo del S&P 500 ({cb['fecha_max']:%d-%m-%Y})" if desde is not None else f'en las últimas {n} ruedas (un mes)'
    destino = ''
    if not fl.empty:
        ref = fl[fl['rol'] == 'refugio']
        ganan = fl[fl['ret'] > 0.3]
        dxy = ch.get('DXY')
        if veredicto != 'Apetito por riesgo' and (ganan.empty or set(ganan['clave']) <= {'Efectivo', 'DXY'}):
            destino = 'a efectivo: casi todo baja y los grandes se quedan líquidos esperando'
        elif not ref.empty and veredicto != 'Apetito por riesgo':
            cat = {'Efectivo': 'efectivo (letras del Tesoro)', 'Bonos 7-10': 'bonos del Tesoro', 'Bonos largos': 'bonos del Tesoro', 'Oro': 'oro', 'DXY': 'dólar', 'Consumo básico': 'sectores defensivos de la bolsa', 'Servicios públicos': 'sectores defensivos de la bolsa', 'Salud': 'sectores defensivos de la bolsa'}
            nombres = list(dict.fromkeys((cat[k] for k in ref[ref['ret'] > 0.3].head(4)['clave']))) or [cat[ref.iloc[0]['clave']]]
            destino = 'a refugios: ' + ' y '.join(nombres[:3])
        else:
            destino = 'a activos de riesgo: ' + ', '.join(fl[fl['rol'] == 'riesgo'].head(3)['clave'])
        if _ok(dxy) and dxy >= r['dolar_fuerte_pct'] and ('dólar' not in destino):
            destino += f'; además el dólar se fortalece {dxy:+.1f}% en el mes'
    curva = _v(c, 'US10Y') - _v(c, 'US3M')
    return {'veredicto': veredicto, 'calma': calma, 'miedo': miedo, 'motivos': motivos, 'caida': cb, 'flujo': fl, 'ventana': ventana, 'destino': destino, 'curva': curva, 'vix': vix}
QUE_MIRAR = {'Huida a refugio': 'Señales de que vuelve la calma: VIX bajando hacia 20, los bonos de empresas riesgosas (HYG) dejan de caer y las empresas chicas (IWM) empiezan a rendir más que el S&P 500.', 'Mixto': 'El mercado está indeciso. Mirá si el VIX baja o sube de 20 y hacia dónde se mueven los bonos de empresas riesgosas (HYG).', 'Apetito por riesgo': 'Señales de que se enfría: VIX que sube de 20, cobre y empresas chicas que dejan de subir, y bonos de empresas riesgosas que caen.'}

def curva_texto(curva: float) -> str:
    if not _ok(curva):
        return 'Curva de tasas: no disponible.'
    if curva < 0:
        return f'Curva invertida ({curva:+.2f} puntos): la tasa a 3 meses paga más que la de 10 años. Históricamente anticipó recesiones (con meses de demora).'
    return f'Curva normal ({curva:+.2f} puntos): la tasa a 10 años paga más que la de 3 meses.'

def perspectiva(le: dict) -> str:
    partes = []
    cb = le['caida']
    if cb:
        partes.append(f"El S&P 500 está a {cb['dd']:.1f}% de su máximo ({cb['estado']}).")
    if _ok(le['vix']):
        partes.append(f"El VIX está en {le['vix']:.0f}.")
    if le['destino']:
        partes.append(f"La plata va {le['destino']}.")
    fl = le['flujo']
    if not fl.empty:
        peor = fl.tail(3)
        partes.append('Lo que más sale: ' + ', '.join((f'{r.clave} {r.ret:+.1f}%' for r in peor.itertuples())) + '.')
    return ' '.join(partes)

def texto_corto(c: dict[str, pd.Series], r_toml: dict | None=None) -> str:
    le = lectura(c, r_toml)
    fl = le['flujo']
    lin = [f"MACRO: {le['veredicto'].upper()}", perspectiva(le)]
    if not fl.empty:
        lin.append(f"Mejores destinos {le['ventana']}: " + ', '.join((f'{r.clave} {r.ret:+.1f}%' for r in fl.head(3).itertuples())))
    t = tabla(c).set_index('clave')
    datos = []
    for k, fmt in (('US10Y', '{:.2f}%'), ('DXY', '{:.1f}'), ('Oro', '{:,.0f}'), ('WTI', '{:.1f}')):
        if k in t.index:
            s1 = t.loc[k, 's1']
            datos.append(f"{k} {fmt.format(t.loc[k, 'valor'])} ({s1:+.2f} pts sem.)" if t.loc[k, 'tipo'] == 'tasa' else f"{k} {fmt.format(t.loc[k, 'valor'])} ({s1:+.1f}% sem.)")
    if datos:
        lin.append(' · '.join(datos))
    lin.append('Qué mirar: ' + QUE_MIRAR[le['veredicto']])
    lin.append('Es una lectura con reglas fijas, no una recomendación.')
    return '\n'.join(lin)

def sensibilidad(valor_cartera: pd.Series, c: dict[str, pd.Series], ruedas: int=63) -> list[dict]:
    out = []
    rc = valor_cartera.pct_change().dropna().iloc[-ruedas:]
    for k in ('S&P 500', 'Nasdaq', 'US10Y', 'DXY', 'VIX', 'Oro', 'WTI', 'Bitcoin'):
        s = c.get(k)
        if s is None:
            continue
        s = s[s.index.day_of_week < 5]
        x = s.diff() if POR_CLAVE[k]['tipo'] in ('tasa', 'nivel') else s.pct_change()
        j = pd.concat([rc, x], axis=1, join='inner').dropna()
        if len(j) < 30:
            continue
        out.append({'clave': k, 'corr': float(j.iloc[:, 0].corr(j.iloc[:, 1]))})
    return out

def corr_texto(k: str, v: float) -> str:
    fuerza = 'mucho' if abs(v) >= 0.6 else 'bastante' if abs(v) >= 0.35 else 'poco'
    if abs(v) < 0.15:
        return f'Tu cartera casi no se relaciona con {k}.'
    return f"Tu cartera se mueve {fuerza} {('en el mismo sentido que' if v > 0 else 'al revés que')} {k}."

def lectura_nivel(ind: dict, valor: float, mes: float, anio: float, r_toml: dict | None=None) -> str:
    r = reglas(r_toml)
    z0, z1 = r['vix'] if ind['clave'] == 'VIX' else r['move']
    zona = 'calma' if valor < z0 else 'tensión' if valor < z1 else 'miedo alto'
    txt = f'En {valor:.0f}: {zona} (hasta {z0:g} calma, desde {z1:g} miedo alto).'
    if _ok(mes) and _ok(anio):
        txt += f' Hace un mes estaba en {valor - mes:.0f} y hace un año en {valor - anio:.0f}.'
    return txt

def lectura_plazos(ind: dict, mes: float, anio: float, valor: float | None=None, r_toml: dict | None=None) -> str:
    if ind['tipo'] == 'nivel' and valor is not None:
        return lectura_nivel(ind, valor, mes, anio, r_toml)
    tasa = ind['tipo'] == 'tasa'
    quieto = 0.05 if tasa else 0.5
    quieto_a = 0.15 if tasa else 2.0

    def f(v):
        return f'{v:+.2f} pts' if tasa else f'{v:+.1f}%'
    if not _ok(mes):
        return ''
    if not _ok(anio):
        anio = 0.0
    sube, baja = (mes > quieto, mes < -quieto)
    a_sube, a_baja = (anio > quieto_a, anio < -quieto_a)
    if not sube and (not baja):
        tend = 'Casi quieto en el mes.'
    elif sube and a_sube:
        tend = f'Viene subiendo: {f(anio)} en el año y {f(mes)} en el mes.'
    elif baja and a_baja:
        tend = f'Viene bajando: {f(anio)} en el año y {f(mes)} en el mes.'
    elif sube and a_baja:
        tend = f'Rebote de corto plazo ({f(mes)} en el mes) dentro de una caída de un año ({f(anio)}).'
    elif baja and a_sube:
        tend = f'Retroceso de corto plazo ({f(mes)} en el mes) dentro de una suba de un año ({f(anio)}).'
    else:
        tend = f'{f(mes)} en el mes; en el año, casi igual ({f(anio)}).'
    sig = ind['sube'] if sube else ind['baja'] if baja else ''
    return (tend + ' ' + sig).strip()
