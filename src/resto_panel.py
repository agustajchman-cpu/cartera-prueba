from __future__ import annotations
import datetime as dt
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf
import guardado as gd
import resto as rs
COLORES = {'Acciones': '#14213D', 'Opciones vendidas': '#6B7689', 'Estructurados': '#C77D0A', 'Bonos': '#5B7DB1', 'Fondos': '#0F8B6D', 'ETF': '#7FB8A8', 'Oro y bitcoin': '#D9B25F', 'Efectivo': '#A9B4C4'}
ICONO = {'Se ejecuta': '🔴', 'Salvado por la estrella': '⭐', 'Cerca de la línea': '🟡', 'Sin datos': '⚪', 'Lejos de la línea': '🟢', 'Capital garantizado': '🔒'}
DOLAR = 'dollar'
EJECUTA = {'Se ejecuta': '🔴 Sí', 'Salvado por la estrella': '🟠 No, la salva', 'Cerca de la línea': '🟡 No, cerca', 'Sin datos': '⚪ Sin datos', 'Lejos de la línea': '🟢 No', 'Capital garantizado': '🔒 No'}

def _d(t: str) -> str:
    return f'{dt.date.fromisoformat(t):%d-%m-%Y}'

@gd.en_disco('precio')
def _cierres_desde(subs: tuple[str, ...], desde: str) -> dict[str, pd.Series]:
    out = {}
    for s in subs:
        h = yf.Ticker(rs.YAHOO.get(s, s)).history(start=desde, auto_adjust=False)
        if len(h):
            c = h['Close'].dropna()
            c.index = c.index.tz_localize(None).normalize()
            out[s] = c
    if len(out) < len(subs):
        raise RuntimeError('Yahoo no devolvió ' + ', '.join((s for s in subs if s not in out)))
    return out

def _cargar(local: bool) -> None:
    if not local:
        return
    if st.session_state.get('foto_ok'):
        f, cambios = st.session_state.pop('foto_ok')
        st.success(f'Actualizado al {_d(f)}. ' + ('Cambios: ' + '; '.join(cambios) + '.' if cambios else 'Sin cambios de cantidades.'))
    with st.expander('Actualizar con los Excel de Cuenta 2 (una vez por mes)'):
        st.caption('Subí juntos los dos archivos, bajados el mismo día: «Holdings» y «Unrealized Gain/Loss». Actualiza toda la app. No se guarda el número de cuenta ni el titular, y queda un respaldo de lo anterior.')
        archs = st.file_uploader('Los dos Excel', type=['xlsx'], key='excel_cuenta2', accept_multiple_files=True)
        if archs and st.button('Actualizar la cartera', type='primary', key='guardar_foto'):
            datos = [a.getvalue() for a in archs]
            lotes = [d for d in datos if rs.es_lotes(d)]
            hold = [d for d in datos if not rs.es_lotes(d)]
            if len(lotes) != 1 or len(hold) != 1:
                st.error('Necesito exactamente dos archivos: un «Holdings» y un «Unrealized Gain/Loss».')
                return
            try:
                st.session_state['foto_ok'] = rs.actualizar(hold[0], lotes[0], rs.RAIZ / 'data' / 'posiciones.csv')
            except ValueError as e:
                st.error(str(e))
            else:
                st.cache_data.clear()
                st.rerun()

def _estructurados(foto: pd.DataFrame, valor_cta1: float, ins: pd.DataFrame, local: bool, usd, cls) -> pd.DataFrame:
    est = foto[foto['grupo'] == 'Estructurados']
    if est.empty:
        return pd.DataFrame()
    supuesta = rs.LINEA
    reales = rs.cargar_barreras()
    fichas = [rs.ficha(d) for d in est['descripcion']]
    subs = tuple(sorted({s for f in fichas for s in f['subs']}))
    emisiones = [f['emision'] for f in fichas if f['emision']]
    cierres = {}
    if subs and emisiones:
        try:
            cierres = _cierres_desde(subs, (dt.date.fromisoformat(min(emisiones)) - dt.timedelta(days=30)).isoformat())
        except Exception as e:
            st.warning(f'No pude traer los precios de las acciones de los estructurados: {str(e)[:120]}. Quedan «Sin datos».')
    e = rs.estructurados(foto, cierres, supuesta, reales, rs.cargar_fechas())
    aj = rs.ajuste(e)
    total, valor = (float(foto['resultado'].sum()), float(foto['valor'].sum()))
    dia = float(ins['resultado_usd'].sum()) - float(foto[foto['grupo'].isin(['Acciones', 'ETF'])]['resultado'].sum()) if len(ins) else 0.0
    real, valor_real = (total + dia + aj['papel'] + aj['mal_ajuste'], valor + dia + aj['papel'] + aj['mal_ajuste'])
    st.markdown(f'\n<div class="band" style="grid-template-columns:repeat(auto-fit,minmax(260px,1fr))">\n  <div><div class="k">Lo que mostraba Cuenta 2 en el último Excel</div><div class="v">{usd(valor)}</div><div class="s {cls(total)}">resultado {usd(total)}</div></div>\n  <div><div class="k">Lo que tenés en realidad, si todo terminara hoy</div><div class="v">{usd(valor_real)}</div><div class="s {cls(real)}">resultado {usd(real)}</div></div>\n  <div><div class="k">Sumando Cuenta 1</div><div class="v">{usd(valor_real + valor_cta1)}</div><div class="s m">total de las dos cuentas</div></div>\n</div>', unsafe_allow_html=True)
    filas = [('Resultado que mostraba Cuenta 2 en el último Excel', total, cls(total)), ('Acciones y ETF: cambio hasta el precio de hoy', dia, cls(dia)), (f"Se suma: baja que no es real ({aj['n_ok']} estructurados que hoy no se ejecutan y devuelven el 100%)", aj['papel'], 'g')]
    if aj['n_mal']:
        filas.append((f"Se ajusta: baja que sí es real ({aj['n_mal']} que hoy se {('ejecuta' if aj['n_mal'] == 1 else 'ejecutan')}; contra lo que pagaste perdés {usd(abs(aj['mal_perdida']))})", aj['mal_ajuste'], cls(aj['mal_ajuste'])))
    filas.append(('Resultado real al día de hoy', real, cls(real)))
    st.markdown('<div class="look">' + ''.join((f'''<div class="it" style="display:flex;justify-content:space-between;gap:1rem{(';font-weight:800' if i == len(filas) - 1 else '')}"><span>{t}</span><span class="{c}" style="white-space:nowrap">{('+' if x > 0 else '')}{usd(x)}</span></div>''' for i, (t, x, c) in enumerate(filas))) + '</div>', unsafe_allow_html=True)
    sin_conf = int((~e['confirmada'] & (e['estado'] != 'Capital garantizado')).sum())
    if sin_conf:
        st.caption(f'Estimación: en {sin_conf} estructurados no tengo el piso del contrato y uso {rs.LINEA}% del precio inicial. No cuenta los cupones y vale solo si el banco emisor paga. Si vendieras hoy, cobrarías lo que muestra Cuenta 2.')
    dura = rs.estructurados(foto, cierres, supuesta, reales, rs.cargar_fechas(), estricta=True)
    aj_d = rs.ajuste(dura)
    if aj_d['n_mal'] > aj['n_mal']:
        real_d = total + dia + aj_d['papel'] + aj_d['mal_ajuste']
        st.warning(f"Falta confirmar la estrella. Acá puede caer una acción sin que se ejecute. En muchos contratos, en cambio, una tiene que estar en su precio inicial o más arriba. Con esa regla hoy se ejecutarían {aj_d['n_mal']} en vez de {aj['n_mal']} y el resultado real sería {usd(real_d)}.".replace('$', '\\$'))
    st.markdown('#### Si cerrara hoy, ¿se ejecuta?')
    v = e.assign(o=e['estado'].map({k: i for i, k in enumerate(ICONO)})).sort_values(['o', 'margen'], na_position='last')
    st.markdown('Cada acción tiene un **piso**. Si al final del contrato queda debajo, cuenta como caída. **Sin estrella**, alcanza con que caiga una para que se ejecute. **Con estrella ⭐**, puede caer una y no pasa nada: se ejecuta si caen 2 o más.')
    st.dataframe(pd.DataFrame({'Estructurado': v['nombre'], 'Estrella': ['⭐' if x else '' for x in v['estrella']], 'Acciones (cambio desde el inicio)': v['cada'], '¿Se ejecuta?': v['estado'].map(EJECUTA), 'Pagaste': v['costo'], 'Valor hoy': v['valor'], 'Cambio': v['resultado'] / v['costo'] * 100, 'Por qué': v['motivo'], 'Para que se ejecute': v['regla'], 'Vence': pd.to_datetime(v['vencimiento'], errors='coerce')}), hide_index=True, width='stretch', height=560, column_config={'Estructurado': st.column_config.TextColumn(pinned=True, width=215, help='El nombre que figura en Cuenta 2. El % es el cupón por año.'), 'Estrella': st.column_config.TextColumn(width=64, help='⭐ = puede caer una acción sin que se ejecute. Vacío = con una alcanza.'), '¿Se ejecuta?': st.column_config.TextColumn(width=112, help='Si cerrara hoy. 🟠 = cayó una, pero la estrella lo salva.'), 'Por qué': st.column_config.TextColumn(width=188), 'Para que se ejecute': st.column_config.TextColumn(width=138), 'Pagaste': st.column_config.NumberColumn(format='$%d', width=72), 'Valor hoy': st.column_config.NumberColumn(format='$%d', width=78, help='Precio de Cuenta 2 en el último Excel. Se actualiza cuando cargás uno nuevo.'), 'Cambio': st.column_config.NumberColumn(format='%.0f%%', width=66, help='Cuánto cambió el valor contra lo que pagaste.'), 'Vence': st.column_config.DateColumn(format='DD-MM-YYYY'), 'Acciones (cambio desde el inicio)': st.column_config.TextColumn(width=270, help='🔴 está debajo de su piso · 🟢 está arriba')})
    st.caption(f"«Valor hoy» es el del último Excel de Cuenta 2 ({_d(str(foto['fecha'].iloc[0]))}). En cada acción: 🔴 debajo del piso · 🟢 arriba. «Cerca» = le falta caer menos de {rs.CERCA:.0f}%. Si se ejecuta o no, se recalcula con el precio de hoy cada vez que abrís la app.")
    if local:
        with st.expander('Cargar el piso real de un contrato'):
            st.caption('Figura como «barrier» o «knock-in» en la ficha del contrato (term sheet), en % del precio inicial. Dejá vacío lo que no sepas.')
            ed = st.data_editor(pd.DataFrame({'id': e['id'], 'Banco': e['emisor'], 'Acciones': e['acciones'], 'Vence': e['vencimiento'], 'Piso real %': pd.Series([reales.get(i) for i in e['id']], dtype='float')}), hide_index=True, width='stretch', disabled=['id', 'Banco', 'Acciones', 'Vence'], key='ed_barreras', column_config={'Piso real %': st.column_config.NumberColumn(min_value=1, max_value=100)})
            if st.button('Guardar pisos', key='guardar_barreras'):
                nuevas = {i: float(b) for i, b in zip(ed['id'], ed['Piso real %']) if pd.notna(b)}
                rs.guardar_barreras({k: x for k, x in reales.items() if k not in set(e['id'])} | nuevas)
                st.rerun()
    return e

def _mezcla(foto: pd.DataFrame, cta1: pd.DataFrame, otros: pd.DataFrame, usd) -> None:
    st.markdown('#### Cuánto son acciones y cuánto es el resto')
    partes = [('Cuenta 2', g, float(x['valor'].sum()), float(x['resultado'].sum())) for g, x in foto.groupby('grupo')]
    for tipo, g in (('Acción', 'Acciones'), ('ETF', 'ETF')):
        x = cta1[cta1['tipo'] == tipo]
        if len(x):
            partes.append(('Cuenta 1', g, float(x['valor'].sum()), float(x['resultado_usd'].sum())))
    for _, r in otros.iterrows():
        c = r['categoria'].lower()
        partes.append(('Cuenta 1', 'Bonos' if 'renta fija' in c else 'Oro y bitcoin' if 'oro' in c else 'Efectivo', float(r['valor_usd']), None))
    p = pd.DataFrame(partes, columns=['cuenta', 'grupo', 'valor', 'resultado'])
    cuenta = st.radio('Cuenta', ['Las dos', 'Cuenta 2', 'Cuenta 1'], horizontal=True, key='resto_cuenta', label_visibility='collapsed')
    if cuenta != 'Las dos':
        p = p[p['cuenta'] == cuenta]
    p['resultado'] = p['resultado'].astype(float)
    g = p.groupby('grupo').agg(valor=('valor', 'sum'), resultado=('resultado', lambda s: s.sum(min_count=1)))
    g = g.reindex([x for x in rs.ORDEN if x in g.index])
    suma = float(g['valor'].sum())
    acc = float(g[g.index.isin(rs.LADO_ACCIONES)]['valor'].sum())
    st.markdown(f'**Acciones: {usd(acc)} ({acc / suma * 100:.0f}%)** · **Resto: {usd(suma - acc)} ({(suma - acc) / suma * 100:.0f}%)** · Total {usd(suma)}'.replace('$', '\\$'))
    fig = go.Figure()
    for k, r in g[g['valor'] > 0].iterrows():
        fig.add_trace(go.Bar(y=['Cartera'], x=[r['valor']], name=k, orientation='h', marker_color=COLORES[k], text=f"{r['valor'] / suma * 100:.0f}%", textposition='inside', hovertemplate=f"{k}: {usd(r['valor'])}<extra></extra>"))
    fig.update_layout(barmode='stack', height=130, margin=dict(l=0, r=0, t=0, b=0), xaxis=dict(visible=False), yaxis=dict(visible=False), legend=dict(orientation='h', y=-0.2, traceorder='normal'), paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
    st.plotly_chart(fig, width='stretch', config={'displayModeBar': False}, key='resto_barra')
    st.dataframe(pd.DataFrame({'Grupo': g.index, 'Valor': g['valor'], 'Peso': g['valor'] / suma * 100, 'Resultado': g['resultado']}), hide_index=True, width='stretch', column_config={'Valor': st.column_config.NumberColumn(format=DOLAR), 'Peso': st.column_config.NumberColumn(format='%.1f%%'), 'Resultado': st.column_config.NumberColumn(format=DOLAR, help='A precio de hoy, sin ajustar los estructurados.')})
    if cuenta != 'Cuenta 2':
        st.caption('Cuenta 1: acciones y ETF a precio de hoy. Sus bonos, oro y bitcoin son el total del estado de cuenta, que no trae el resultado.')

def _evolucion(fs: dict[str, pd.DataFrame]) -> None:
    st.markdown('#### Evolución de Cuenta 2')
    fechas = list(fs)
    if len(fechas) < 2:
        st.info('Esta es la primera foto. Con la próxima aparece la comparación por semana, mes y año.')
        return
    modo = st.radio('Comparar contra', ['Hace una semana', 'Hace un mes', 'Hace un año', 'Primera foto'], horizontal=True, key='resto_periodo')
    ant = fechas[0] if modo == 'Primera foto' else rs.anterior(fechas, {'Hace una semana': 7, 'Hace un mes': 30, 'Hace un año': 365}[modo])
    if not ant:
        st.info(f'Todavía no hay una foto de {modo.lower()}.')
        return
    k = rs.comparar(fs[ant], fs[fechas[-1]])
    st.caption(f'Del {_d(ant)} al {_d(fechas[-1])}. Las compras y ventas también mueven estos números.')
    nombres = {'valor_antes': 'Valor antes', 'valor_ahora': 'Valor ahora', 'cambio_valor': 'Cambio de valor', 'cambio_resultado': 'Cambio de resultado'}
    st.dataframe(k[['grupo', *nombres]].rename(columns={'grupo': 'Grupo', **nombres}), hide_index=True, width='stretch', column_config={c: st.column_config.NumberColumn(format=DOLAR) for c in nombres.values()})

def panel(cta1: pd.DataFrame, ins: pd.DataFrame, otros: pd.DataFrame, local: bool, usd, cls) -> None:
    fs = rs.fotos()
    if not fs:
        st.info('Todavía no hay ninguna foto de Cuenta 2. Cargá el Excel «Holdings» para empezar.')
        _cargar(local)
        return
    fecha, foto = list(fs.items())[-1]
    st.caption(f'Estructurados, acciones y ETF: con los precios de hoy. Bonos, fondos y opciones: Excel de Cuenta 2 del {_d(fecha)}.')
    valor_cta1 = float(cta1['valor'].sum()) + float(otros['valor_usd'].sum())
    e = _estructurados(foto, valor_cta1, ins, local, usd, cls)
    st.divider()
    _mezcla(foto, cta1, otros, usd)
    c1, c2 = st.columns(2, gap='large')
    with c1:
        if len(e):
            st.markdown('**¿De qué acciones dependen tus estructurados?**')
            st.dataframe(rs.exposicion(e).rename(columns={'subs': 'Acción', 'cuantos': 'Estructurados', 'nominal': 'Monto que depende'}), hide_index=True, width='stretch', height=320, column_config={'Monto que depende': st.column_config.NumberColumn(format=DOLAR)})
            st.caption('Si uno depende de tres acciones, cuenta entero en las tres. Por eso la columna no se suma.')
    with c2:
        st.markdown('**Bonos, fondos y ETF de Cuenta 2**')
        x = foto[foto['grupo'].isin(['Bonos', 'Fondos', 'ETF'])].sort_values(['grupo', 'valor'], ascending=[True, False])
        st.dataframe(pd.DataFrame({'Grupo': x['grupo'], 'Nombre': x['descripcion'].str.slice(0, 48).str.title(), 'Valor': x['valor'], 'Resultado': x['resultado'], 'Vence': pd.to_datetime(x['vencimiento'], errors='coerce')}), hide_index=True, width='stretch', height=320, column_config={'Valor': st.column_config.NumberColumn(format=DOLAR), 'Resultado': st.column_config.NumberColumn(format=DOLAR), 'Vence': st.column_config.DateColumn(format='DD-MM-YYYY')})
        st.caption('Los bonos también devuelven su valor nominal al vencer, si el emisor paga.')
    st.divider()
    _evolucion(fs)
    _cargar(local)
