import os
import time
os.environ.setdefault("TZ", "Europe/Madrid")
if hasattr(time, "tzset"):
    time.tzset()
os.environ.setdefault("MI_CARTERA_PRECARGA", "0")
os.environ.setdefault("MI_CARTERA_COPIA_PRIMERO", "1")
import datetime as dt
import sys
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
sys.path.insert(0, str(Path(__file__).parent / 'src'))
import calculos as cx
import candidatas as cd_
import alertas as al
import analisis as an
import datos as dm
import editar as ed
import glosario as gl
import grafico as gf
import guardado as gd
import oportunidades as op
import macro as mac
import semana as sm
import resto as rs_
import resto_panel as rp
import importlib
for _m in (rs_, rp):
    _v = Path(_m.__file__).stat().st_mtime_ns
    if getattr(_m, '_version', None) != _v:
        importlib.reload(_m)
        _m._version = _v
RAIZ = Path(__file__).parent
INK, GAIN, LOSS, AMBER, MUTE = ('#14213D', '#0F8B6D', '#D64550', '#C77D0A', '#6B7689')
st.set_page_config(page_title='Mi cartera', page_icon=str(RAIZ / 'assets' / 'icono.png'), layout='wide')
import os
LOCAL = False
import web_leer
CARTEL_WEB = web_leer.entrar()
st.markdown(f"""\n<style>\n@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');\nhtml, body, [class*="css"], .stApp, button, input, textarea {{ font-family: 'Plus Jakarta Sans', system-ui, sans-serif !important; }}\n[data-testid="stToolbar"], [data-testid="stDecoration"], footer, #MainMenu {{ display: none !important; }}\n.block-container {{ padding-top: 3.6rem; padding-bottom: 3rem; max-width: 1500px; }}\nh1, h2, h3 {{ letter-spacing: -0.02em; color: {INK}; }}\n.top {{ display:flex; justify-content:space-between; align-items:baseline; gap:1rem; flex-wrap:wrap; }}\n.top h1 {{ font-size: 1.7rem; font-weight: 800; margin: 0; padding: 0; }}\n.top .sub {{ color:{MUTE}; font-size:.85rem; }}\n.band {{ display:grid; grid-template-columns: 1.4fr 1fr 1fr 1fr .8fr; border-top:3px solid {INK}; margin:.9rem 0 1.1rem; background:#fff; }}\n.band > div {{ padding:.9rem 1.1rem; border-right:1px solid #DCE1E8; }}\n.band > div:last-child {{ border-right:none; }}\n.band .k {{ color:{MUTE}; font-size:.8rem; font-weight:500; }}\n.band .v {{ font-size:1.9rem; font-weight:800; line-height:1.15; font-variant-numeric: tabular-nums; }}\n.band .s {{ font-size:.85rem; font-weight:600; font-variant-numeric: tabular-nums; }}\n.g {{ color:{GAIN}; }} .r {{ color:{LOSS}; }} .a {{ color:{AMBER}; }} .m {{ color:{MUTE}; }}\n.look h4 {{ margin:.1rem 0 .6rem; font-size:1.05rem; font-weight:800; }}\n.look .it {{ padding:.55rem 0; border-top:1px solid #DCE1E8; font-size:.9rem; line-height:1.35; }}\n.look .it b {{ font-weight:700; }}\n.look .ic {{ display:inline-block; width:1.1rem; font-weight:800; }}\n.stTabs [data-baseweb="tab-list"] {{ gap: 1.6rem; border-bottom:1px solid #CBD2DC; }}\n.stTabs [data-baseweb="tab"] {{ font-weight:700; font-size:1rem; padding:.5rem 0; }}\n[data-testid="stDataFrame"] {{ border:1px solid #DCE1E8; }}\n@media (max-width: 900px) {{ .band {{ grid-template-columns: 1fr 1fr; }} }}\n</style>\n""", unsafe_allow_html=True)

def n(x, dec=2):
    if x is None or pd.isna(x):
        return 'no disponible'
    return f'{x:,.{dec}f}'.replace(',', 'X').replace('.', ',').replace('X', '.')

def usd(x, dec=0):
    if x is None or pd.isna(x):
        return 'no disponible'
    return ('-' if x < 0 else '') + '$' + n(abs(x), dec)

def pct(x):
    if x is None or pd.isna(x):
        return 'no disponible'
    return ('+' if x > 0 else '') + n(x, 1) + '%'

def flecha(x):
    return '▲' if x and x > 0 else '▼' if x and x < 0 else '■'

def cls(x):
    return 'g' if x and x > 0 else 'r' if x and x < 0 else 'm'

def color(v):
    if v is None or pd.isna(v) or v == 0:
        return ''
    return f'color: {GAIN}' if v > 0 else f'color: {LOSS}'
try:
    base = cx.cargar_posiciones(RAIZ / 'data' / 'posiciones.csv')
except Exception as e:
    st.error(f'No pude leer data/posiciones.csv: {e}')
    st.stop()
st.info(CARTEL_WEB)
todos = tuple(sorted(base['ticker'].unique()))
pr = dm.precios(todos)
errores = pr.pop('_errores', {})
if not pr:
    dm.precios.clear()
    st.error('Yahoo Finance no devolvió precios ahora (sin conexión o demasiados pedidos seguidos). Esperá unos minutos y tocá «Actualizar precios» o recargá la página.')
    st.stop()
vivos = dm.nombres(todos)
mini = dm.minis(todos)
base['nombre'] = [vivos.get(t) or n_csv for t, n_csv in zip(base['ticker'], base['nombre'])]
df_all = cx.con_precios(base[base['ticker'].isin(pr)], pr)
fechas = sorted({v['fecha'] for v in pr.values()})
cierre = dt.date.fromisoformat(fechas[-1]).strftime('%d-%m-%Y') if fechas else '?'
etq_dia = 'Hoy' if fechas and fechas[-1] == dt.date.today().isoformat() else f'Última rueda ({dt.date.fromisoformat(fechas[-1]):%d-%m})' if fechas else 'Hoy'
a1, a2, a3 = st.columns([6, 1.2, 1.2])
a1.markdown(f'<div class="top"><h1>Mi cartera</h1><span class="sub">Cierre del {cierre} · yfinance, con demora de unos 15 minutos · actualizado {dt.datetime.now():%H:%M}</span></div>', unsafe_allow_html=True)
with a2.popover('Filtros', width='stretch'):
    cuentas = st.multiselect('Cuenta', sorted(df_all['cuenta'].unique()), default=sorted(df_all['cuenta'].unique()))
    tipos = st.multiselect('Tipo', sorted(df_all['tipo'].unique()), default=sorted(df_all['tipo'].unique()))
if a3.button('Actualizar precios', width='stretch'):
    st.cache_data.clear()
    gd.olvidar_precios()
    web_leer.olvidar()
    st.rerun()
if errores:
    st.warning('Sin datos para: ' + ', '.join((f'{t} ({m})' for t, m in errores.items())) + '. No entran en los totales.')
df = df_all[df_all['cuenta'].isin(cuentas) & df_all['tipo'].isin(tipos)].copy()
if df.empty:
    st.info('No hay posiciones con esos filtros. Abrí «Filtros» y elegí al menos una cuenta y un tipo.')
    st.stop()
df['peso_pct'] = df['valor'] / df['valor'].sum() * 100
t = cx.totales(df)
st.markdown(f"""\n<div class="band">\n  <div><div class="k">Valor en acciones y ETF</div><div class="v">{usd(t['valor'])}</div><div class="s m">{len(df)} posiciones · costo {usd(t['costo'])}</div></div>\n  <div><div class="k">Resultado desde la compra</div><div class="v {cls(t['resultado_usd'])}">{flecha(t['resultado_usd'])} {usd(abs(t['resultado_usd']))}</div><div class="s {cls(t['resultado_usd'])}">{pct(t['resultado_pct'])}</div></div>\n  <div><div class="k">{etq_dia}</div><div class="v {cls(t['dia_usd'])}">{flecha(t['dia_usd'])} {usd(abs(t['dia_usd']))}</div><div class="s {cls(t['dia_usd'])}">{pct(t['dia_pct'])}</div></div>\n  <div><div class="k">En ganancia</div><div class="v g">{t['ganan']}</div><div class="s m">posiciones</div></div>\n  <div><div class="k">En pérdida</div><div class="v r">{t['pierden']}</div><div class="s m">posiciones</div></div>\n</div>\n""", unsafe_allow_html=True)
tk = df.groupby('ticker').agg(nombre=('nombre', 'first'), tipo=('tipo', 'first'), valor=('valor', 'sum'), costo=('costo_total_usd', 'sum'), cantidad=('cantidad', 'sum'), sin_fecha=('fecha_compra', lambda s: int(s.isna().sum()))).reset_index()
tk['res_pct'] = (tk['valor'] / tk['costo'] - 1) * 100
tk['dia_pct'] = tk['ticker'].map(lambda x: (pr[x]['price'] / pr[x]['prev'] - 1) * 100)
tk['peso'] = tk['valor'] / tk['valor'].sum() * 100
tk['rsi'] = tk['ticker'].map(lambda x: mini.get(x, {}).get('rsi'))
tab_hoy, tab_mac, tab_sem, tab_pos, tab_res, tab_det, tab_rie, tab_opo, tab_glo = st.tabs(['Hoy', 'Macro', 'Semana', 'Posiciones', 'Resto de la cartera', 'Gráfico', 'Riesgo', 'Oportunidades', 'Glosario'])
with tab_glo:
    gl.panel()
with tab_hoy:
    izq, der = st.columns([3.2, 1.3], gap='large')
    with izq:
        modo = st.radio('Colorear los bloques por', ['Cómo van hoy', 'Resultado desde la compra'], horizontal=True, label_visibility='collapsed')
        col, tope = ('dia_pct', 4.0) if modo.startswith('Cómo') else ('res_pct', 40.0)
        etq = [f'{flecha(v)} {pct(v)}' for v in tk[col]]
        fig = go.Figure(go.Treemap(labels=[' '] + list(tk['ticker']), parents=[''] + [' '] * len(tk), values=[0] + list(tk['valor']), customdata=[('', '', '', '')] + list(zip(etq, tk['nombre'], tk['valor'].map(usd), tk['peso'].map(lambda v: n(v, 1) + '%'))), text=[''] + etq, texttemplate='<b>%{label}</b><br>%{text}', textposition='middle center', hovertemplate='<b>%{label}</b> · %{customdata[1]}<br>%{customdata[0]}<br>Valor %{customdata[2]} · %{customdata[3]} de la cartera<extra></extra>', marker=dict(colors=[0] + list(tk[col].clip(-tope, tope)), cmin=-tope, cmax=tope, cmid=0, line=dict(width=2, color='#EEF1F5'), colorscale=[[0, LOSS], [0.5, '#E6EAF0'], [1, GAIN]], showscale=False), tiling=dict(pad=0), textfont=dict(size=17), root=dict(color='rgba(0,0,0,0)'), pathbar=dict(visible=False)))
        fig.update_layout(height=470, margin=dict(l=0, r=0, t=4, b=0), paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', uniformtext=dict(minsize=10, mode='show'))
        st.plotly_chart(fig, width='stretch', theme=None, config={'displayModeBar': False})
        st.caption('Cada bloque es una posición (todas tus cuentas juntas): el tamaño es cuánto pesa en la cartera y el color, cuánto sube (verde) o baja (rojo). Pasá el mouse para ver el detalle.')
    with der:
        items = []
        mov = tk.sort_values('dia_pct')
        for _, r in pd.concat([mov.tail(2).iloc[::-1], mov.head(2)]).iterrows():
            items.append((cls(r['dia_pct']), flecha(r['dia_pct']), f"<b>{r['ticker']}</b> {pct(r['dia_pct'])} hoy", 'mayor movimiento del día'))
        for _, r in tk[tk['res_pct'] < -15].sort_values('valor', ascending=False).iterrows():
            items.append(('r', '▼', f"<b>{r['ticker']}</b> está {pct(r['res_pct'])} desde la compra", f"{usd(r['valor'])} invertidos"))
        for _, r in tk[tk['peso'] > 20].iterrows():
            items.append(('a', '◆', f"<b>{r['ticker']}</b> pesa {n(r['peso'], 1)}% de la cartera", 'concentración alta'))
        for _, r in tk[tk['rsi'].notna() & ((tk['rsi'] > 70) | (tk['rsi'] < 30))].iterrows():
            items.append(('a', '◆', f"<b>{r['ticker']}</b> con RSI {n(r['rsi'], 0)}", 'sobrecompra (arriba de 70)' if r['rsi'] > 70 else 'sobreventa (debajo de 30)'))
        sf = int(df['fecha_compra'].isna().sum())
        if sf:
            items.append(('a', '◆', f'<b>{sf} posiciones</b> sin fecha de compra', 'se completa en data/posiciones.csv'))
        html = '<div class="look"><h4>Qué mirar hoy</h4>' + ''.join((f'<div class="it"><span class="ic {c}">{ic}</span>{txt}<br><span class="m" style="margin-left:1.1rem">{sub}</span></div>' for c, ic, txt, sub in items)) + '</div>'
        st.markdown(html, unsafe_allow_html=True)
        st.caption('Es información para mirar, no una recomendación.')

@gd.en_disco('precio')
def _alertas(tickers: tuple[str, ...]):
    r = al.cargar_reglas(RAIZ / 'reglas.toml')
    cierres = al.traer_cierres(list(tickers))
    if not cierres:
        raise RuntimeError('Yahoo no devolvió precios')
    res = al.analizar_todo(cierres, r)
    semana = {t: (float(s_.iloc[-1]) / float(s_.iloc[-6]) - 1) * 100 for t, s_ in cierres.items() if len(s_) > 6}
    return (al.principal(al.niveles(res)), semana, r)
with tab_pos:
    try:
        alerta_t, semana_t, reglas_al = _alertas(todos)
    except Exception as e:
        alerta_t, semana_t, reglas_al = ({}, {}, None)
        st.warning(f'No pude calcular las alertas ahora: {str(e)[:120]}. Probá «Actualizar precios».')
    n_f = sum((1 for e in alerta_t.values() if e['nivel'] == 'fuerte'))
    if alerta_t:
        st.markdown(f'**Alertas hoy:** {n_f} fuertes y {len(alerta_t) - n_f} medias. ' + ' · '.join((f"{al.etiqueta(e).split(' ')[0]} {t}" for t, e in alerta_t.items())))
    vista = pd.DataFrame({'Ticker': df['ticker'], 'Empresa': df['nombre'], 'Alerta': df['ticker'].map(lambda x: al.etiqueta(alerta_t[x]) if x in alerta_t else ''), 'Últimos 60 días': df['ticker'].map(lambda x: mini.get(x, {}).get('serie')), 'Hoy': df['var_dia_pct'], 'Semana': df['ticker'].map(semana_t), 'Valor': df['valor'], 'Resultado US$': df['resultado_usd'], 'Resultado %': df['resultado_pct'], 'Peso %': df['peso_pct'], 'Compra': df['fecha_compra'].map(lambda d: d.strftime('%d-%m-%Y') if pd.notna(d) else 'falta fecha'), 'Cantidad': df['cantidad'], 'P. compra': df['precio_compra'], 'P. actual': df['precio_actual'], 'Costo': df['costo_total_usd'], 'Cuenta': df['cuenta'], 'Tipo': df['tipo'], 'Días': df['dias'].map(lambda v: '-' if pd.isna(v) else str(int(v)))}).sort_values('Valor', ascending=False).reset_index(drop=True)

    def _var_total(pct):
        ok = pct.notna() & vista['Valor'].notna()
        antes = (vista['Valor'][ok] / (1 + pct[ok] / 100)).sum()
        return (vista['Valor'][ok].sum() / antes - 1) * 100 if antes else None
    costo_t, res_t = (vista['Costo'].sum(), vista['Resultado US$'].sum())
    total = pd.DataFrame([{'Ticker': 'TOTAL', 'Empresa': f'{len(df)} posiciones', 'Alerta': '', 'Últimos 60 días': None, 'Hoy': _var_total(vista['Hoy']), 'Semana': _var_total(vista['Semana']), 'Valor': vista['Valor'].sum(), 'Resultado US$': res_t, 'Resultado %': res_t / costo_t * 100 if costo_t else None, 'Peso %': vista['Peso %'].sum(), 'Compra': '', 'Cantidad': float('nan'), 'P. compra': float('nan'), 'P. actual': float('nan'), 'Costo': costo_t, 'Cuenta': '', 'Tipo': '', 'Días': ''}])
    vista = pd.concat([total, vista], ignore_index=True)
    estilo = vista.style.map(color, subset=['Hoy', 'Semana', 'Resultado US$', 'Resultado %']).apply(lambda f: ['background-color: rgba(120,140,170,0.22); font-weight: bold' if f.name == 0 else '' for _ in f], axis=1)
    st.dataframe(estilo, hide_index=True, width='stretch', height=min(60 + 36 * len(vista), 560), column_config={'Ticker': st.column_config.TextColumn(pinned=True, width='small'), 'Empresa': st.column_config.TextColumn(width='medium'), 'Últimos 60 días': st.column_config.LineChartColumn(width='small'), 'Hoy': st.column_config.NumberColumn(format='%+.1f%%'), 'Semana': st.column_config.NumberColumn(format='%+.1f%%', help='Cómo le fue en las últimas 5 ruedas.'), 'Alerta': st.column_config.TextColumn(width='large', help='🔴 baja fuerte · 🟠 baja media · 🟢 suba fuerte · 🔵 suba media. Cómo se arma: en el desplegable de abajo de la tabla.'), 'Valor': st.column_config.NumberColumn(format='dollar'), 'Resultado US$': st.column_config.NumberColumn(format='dollar'), 'Resultado %': st.column_config.NumberColumn(format='%+.1f%%'), 'Peso %': st.column_config.NumberColumn(format='%.1f%%'), 'Cantidad': st.column_config.NumberColumn(format='localized'), 'P. compra': st.column_config.NumberColumn(format='dollar'), 'P. actual': st.column_config.NumberColumn(format='dollar'), 'Costo': st.column_config.NumberColumn(format='dollar')})
    if reglas_al:
        ra = reglas_al
        with st.expander('¿Cómo se arman las alertas?'):
            st.markdown(f"Cada día se compara el precio de cierre con su punto más alto reciente (para las bajas) o el más bajo (para las subas).\n- 🔴 **Baja fuerte:** cayó **{ra['baja']['s13'][1]:g}% o más desde su máximo de 3 meses**, o **{ra['baja']['s52'][1]:g}% o más desde su máximo del año**. Es una caída larga: conviene revisar si cambió algo en la empresa.\n- 🟠 **Baja media:** cayó unos **{ra['baja']['s1'][0]:g}% en la semana** o **{ra['baja']['s4'][0]:g}% desde su máximo del mes** (una caída rápida), o se está acercando a una fuerte.\n- 🟢 **Suba fuerte:** subió **{ra['suba']['s13'][1]:g}% desde su mínimo de 3 meses** o **{ra['suba']['s52'][1]:g}% desde su mínimo del año**. Puede ser momento de pensar si tomar parte de la ganancia.\n- 🔵 **Suba media:** subió unos **{ra['suba']['s1'][0]:g}% en la semana** o **{ra['suba']['s4'][0]:g}% desde su mínimo del mes** (una suba rápida), o se acerca a una fuerte.\n\nEsos porcentajes son para acciones tranquilas. En las que se mueven más se piden movimientos más grandes (× {ra['mult_media']:g} o × {ra['mult_alta']:g}), así no viven en alerta: Nvidia necesita moverse {(ra['mult_alta'] - 1) * 100:.0f}% más que McDonald's.\nSi una acción tiene una baja y una suba a la vez (por ejemplo, rebotó mucho desde el mínimo pero sigue lejos del máximo), se muestra la baja.\nLos porcentajes se cambian en `reglas propias`, sección `[alertas]`.")
    st.caption('La fila TOTAL suma valor, costo, resultado y peso; «Hoy» y «Semana» son lo que se movió toda la cartera. Hacé clic en el título de una columna para ordenar (la fila TOTAL también se ordena: volvé a tocar el título hasta que quede arriba).  Arrastrá hacia la derecha para ver más columnas. «falta fecha»: la fecha de compra todavía no se cargó. El precio de compra de Cuenta 2 es el promedio que informa el broker.')
    st.divider()
    ruta_csv = RAIZ / 'data' / 'posiciones.csv'
    with st.expander('Agregar o quitar una posición') if LOCAL else st.empty():
        if not LOCAL:
            st.caption('Modo solo lectura: las posiciones se cargan desde la PC principal.')
        else:
            if 'aviso_pos' in st.session_state:
                st.success(st.session_state.pop('aviso_pos'))
            modo = st.radio('¿Qué querés hacer?', ['Agregar', 'Quitar'], horizontal=True, key='pos_modo')
            if modo == 'Agregar':
                with st.form('form_agregar', clear_on_submit=True):
                    c1, c2 = st.columns(2)
                    cuenta_n = c1.selectbox('Cuenta', ed.CUENTAS)
                    ticker_n = c2.text_input('Ticker (por ejemplo AAPL)')
                    nombre_n = st.text_input('Nombre de la empresa (opcional)')
                    c3, c4 = st.columns(2)
                    tipo_n = c3.selectbox('Tipo', ed.TIPOS)
                    cantidad_n = c4.number_input('Cantidad', min_value=0.0, step=1.0, format='%g')
                    c5, c6 = st.columns(2)
                    costo_n = c5.number_input('Costo total en US$', min_value=0.0, step=1.0, format='%.2f')
                    fecha_n = c6.date_input('Fecha de compra (opcional)', value=None, max_value=dt.date.today())
                    enviar = st.form_submit_button('Agregar posición')
                if enviar:
                    errs = ed.validar_nueva(cuenta_n, ticker_n, nombre_n, tipo_n, cantidad_n, costo_n, fecha_n)
                    tk_n = (ticker_n or '').strip().upper()
                    if not errs and tk_n not in dm.precios((tk_n,)):
                        errs.append(f'No encontré datos de {tk_n} en yfinance. Revisá el ticker.')
                    if errs:
                        for e in errs:
                            st.error(e)
                    else:
                        ed.agregar(ruta_csv, cuenta_n, tk_n, nombre_n, tipo_n, cantidad_n, costo_n, fecha_n)
                        st.session_state['aviso_pos'] = f'Agregado: {tk_n} en la cuenta {cuenta_n}.'
                        st.rerun()
            else:
                crudo = ed.leer_crudo(ruta_csv)
                if crudo.empty:
                    st.info('No hay posiciones para quitar.')
                else:
                    i_q = st.selectbox('Posición a quitar', list(range(len(crudo))), format_func=lambda i: f"{crudo.iloc[i]['cuenta']} · {crudo.iloc[i]['ticker']} · cantidad {crudo.iloc[i]['cantidad']}", key='pos_quitar')
                    tk_q = crudo.iloc[i_q]['ticker']
                    conf = st.checkbox(f'Confirmo que quiero quitar {tk_q} de la cartera')
                    if st.button('Quitar posición', disabled=not conf, type='primary'):
                        ed.quitar(ruta_csv, i_q)
                        st.session_state['aviso_pos'] = f'Quitado: {tk_q}.'
                        st.rerun()
with tab_det:
    orden = tk.sort_values('valor', ascending=False)['ticker'].tolist()
    nombres_ = dict(zip(tk['ticker'], tk['nombre']))
    elegido = st.selectbox('Elegí una posición', orden, format_func=lambda x: f'{x} · {nombres_[x]}')
    a = cx.consolidar(df, elegido)
    px = pr[elegido]['price']
    dia = (px / pr[elegido]['prev'] - 1) * 100
    st.markdown(f"### {elegido} · {a['nombre']}")
    st.caption(f"{a['tipo']} · cuenta {a['cuentas']}")
    if a['posiciones'] == a['con_fecha'] and a['fecha']:
        cuando = f"Compraste el **{a['fecha']:%d-%m-%Y}** ({(dt.date.today() - a['fecha']).days} días atrás)"
    elif a['con_fecha'] == 0:
        cuando = '**Falta la fecha de compra**'
    else:
        cuando = f"Primera compra el **{a['fecha']:%d-%m-%Y}**; en otra cuenta falta la fecha"
    st.markdown(f"{cuando}: {n(a['cantidad'], 0)} a un promedio de ${n(a['precio_promedio'])}. Hoy ${n(px)} → <span class='{cls(a['resultado_usd'])}'><b>{flecha(a['resultado_usd'])} {usd(abs(a['resultado_usd']))} ({pct(a['resultado_pct'])})</b></span>. Pesa {n(a['peso_pct'], 1)}% de la cartera.", unsafe_allow_html=True)
    gf.panel(elegido, 'det', a['precio_promedio'])
    st.markdown('#### Análisis completo')
    st.caption('Lo más importante que miran los analistas, explicado en simple: qué dicen los analistas, qué dice el precio, cómo vienen los resultados y la salud de la empresa.')
    an.panel(elegido, 'det', es_etf=a['tipo'] == 'ETF')
    lugar_valor = st.container()
    izq, der = st.columns([3, 2], gap='large')
    tec = dm.tecnico(elegido)
    with izq:
        st.markdown('**Seguimiento**')
        seg = {'Precio actual': f'${n(px)}', 'Hoy': pct(dia), 'Máximo de 52 semanas': f"${n(pr[elegido]['hi52'])} ({pct((px / pr[elegido]['hi52'] - 1) * 100)})", 'Mínimo de 52 semanas': f"${n(pr[elegido]['lo52'])} ({pct((px / pr[elegido]['lo52'] - 1) * 100)})"}
        dc = dm.desde_compra(elegido, a['fecha'].isoformat()) if a['fecha'] else {}
        if dc:
            seg['Máximo desde tu compra'] = f"${n(dc['max'])}"
            seg['Mínimo desde tu compra'] = f"${n(dc['min'])}"
        else:
            seg['Desde tu compra'] = 'necesita la fecha de compra'
        st.table(pd.Series(seg, name='').to_frame())
    with der:
        st.markdown('**Técnico**')
        rsi = tec.get('rsi')
        estado = '' if rsi is None else ' · sobrecompra' if rsi > 70 else ' · sobreventa' if rsi < 30 else ' · neutral'
        s50, s200 = (tec.get('sma50'), tec.get('sma200'))
        if s50 is None:
            tendencia = 'no disponible'
        elif s200:
            tendencia = 'Alcista (sobre medias 50 y 200)' if px > s50 > s200 else 'Bajista (bajo medias 50 y 200)' if px < s50 < s200 else 'Mixta'
        else:
            tendencia = 'Sobre la media de 50' if px > s50 else 'Bajo la media de 50'
        macd = tec.get('macd_hist')
        tabla_t = {'RSI (14)': f'{n(rsi, 0)}{estado}' if rsi is not None else 'no disponible', 'Media 50 días': usd(s50, 2) if s50 else 'no disponible', 'Media 200 días': usd(s200, 2) if s200 else 'no disponible', 'Tendencia': tendencia, 'MACD (histograma)': n(macd, 2) if macd is not None else 'no disponible', 'ADX (fuerza de tendencia)': n(tec.get('adx'), 0) if tec.get('adx') is not None else 'no disponible', 'Volatilidad anual': f"{n(tec['vol_anual'], 1)}%" if tec.get('vol_anual') else 'no disponible'}
        st.table(pd.Series(tabla_t, name='').to_frame())
        fu = dm.fundamental(elegido)
        if a['tipo'] == 'Acción':
            st.markdown('**Fundamental**')
            dy = fu.get('dividendYield')
            tabla_f = {'P/E': n(fu.get('trailingPE'), 1), 'P/E proyectado': n(fu.get('forwardPE'), 1), 'Dividendo': f'{n(dy, 2)}%' if dy else 'no paga / no disponible', 'Sector': fu.get('sector') or 'no disponible', 'Capitalización': f"US$ {n(fu['marketCap'] / 1000000000.0, 1)} mil millones" if fu.get('marketCap') else 'no disponible', 'Precio objetivo analistas': usd(fu['targetMeanPrice'], 2) if fu.get('targetMeanPrice') else 'no disponible'}
        else:
            st.markdown('**Fundamental (ETF)**')
            tabla_f = {'P/E': 'no aplica (ETF)', 'Categoría / costo anual': 'no disponible en yfinance para este fondo'}
        st.table(pd.Series(tabla_f, name='').to_frame())
        st.markdown('**Riesgo**')
        rk = dm.riesgo(elegido)
        tabla_r = {'Peso en tu cartera': f"{n(a['peso_pct'], 1)}%", 'Resultado en US$': usd(a['resultado_usd']), 'Costo': usd(a['costo']), 'Valor': usd(a['valor'])}
        if dc:
            tabla_r['Caída máxima desde tu compra'] = pct((dc['min'] / a['precio_promedio'] - 1) * 100)
        for k, etq_, f_ in (('beta', 'Beta', lambda v: n(v, 2)), ('sharpe_ratio', 'Ratio de Sharpe (1 año)', lambda v: n(v, 2)), ('max_drawdown', 'Caída máxima (1 año)', lambda v: n(v, 1) + '%')):
            if isinstance(rk.get(k), (int, float)):
                tabla_r[etq_] = f_(rk[k])
        v95 = (rk.get('var') or {}).get('var_95_daily')
        if isinstance(v95, (int, float)):
            tabla_r['Pérdida diaria probable (VaR 95%)'] = n(v95, 1) + '%'
        st.table(pd.Series(tabla_r, name='').to_frame())
with tab_rie:
    cc = cx.concentracion(df)
    r1, r2 = st.columns([2, 3], gap='large')
    with r1:
        st.markdown('**¿Dónde está el peso de tu cartera?**')
        top2 = cc.head(2)['peso_pct'].sum()
        st.markdown(f"Las **2 posiciones más grandes** ({', '.join(cc.head(2)['ticker'])}) suman **{n(top2, 1)}%** de la cartera. Las 5 más grandes, {n(cc.head(5)['peso_pct'].sum(), 1)}%.")
        st.dataframe(cc.head(10).rename(columns={'ticker': 'Ticker', 'valor': 'Valor', 'peso_pct': 'Peso %', 'acumulado_pct': 'Acumulado %'}), hide_index=True, width='stretch', column_config={'Valor': st.column_config.NumberColumn(format='dollar'), 'Peso %': st.column_config.NumberColumn(format='%.1f%%'), 'Acumulado %': st.column_config.NumberColumn(format='%.1f%%')})
    with r2:
        barra = go.Figure(go.Bar(x=cc['ticker'], y=cc['peso_pct'], marker_color=[AMBER if v > 20 else INK for v in cc['peso_pct']]))
        barra.update_layout(height=340, margin=dict(l=0, r=0, t=10, b=0), yaxis_title='% de la cartera', plot_bgcolor='#fff', paper_bgcolor='rgba(0,0,0,0)')
        barra.update_yaxes(gridcolor='#DCE1E8')
        st.plotly_chart(barra, width='stretch', config={'displayModeBar': False})
        st.caption('En ámbar, las posiciones que pesan más de 20% de la cartera.')
reglas = op.cargar_reglas(RAIZ / 'reglas.toml')
wl = pd.read_csv(RAIZ / 'data' / 'watchlist.csv', dtype=str).fillna('')
otros = pd.read_csv(RAIZ / 'data' / 'otros_activos.csv')
mezcla = pd.concat([pd.DataFrame({'categoria': ['Acciones y ETF'], 'valor_usd': [df_all['valor'].sum()]}), otros[['categoria', 'valor_usd']]], ignore_index=True)
total_cartera = float(mezcla['valor_usd'].sum())
mezcla['pct'] = mezcla['valor_usd'] / total_cartera * 100
sec = dm.sectores(tuple(sorted(set(base['ticker']) | set(wl['ticker']))))
df_all['sector'] = df_all['ticker'].map(sec)
peso_sector = (df_all.groupby('sector')['valor'].sum() / total_cartera * 100).sort_values(ascending=False)
with tab_rie:
    st.divider()
    m1, m2 = st.columns([3, 2], gap='large')
    with m1:
        st.markdown('**¿Cuánto tenés en cada tipo de inversión?**')
        paleta = [INK, '#5B7DB1', AMBER, '#A9B4C4']
        bar = go.Figure()
        for i, r_ in mezcla.iterrows():
            bar.add_trace(go.Bar(y=['Cartera'], x=[r_['pct']], name=r_['categoria'], orientation='h', marker_color=paleta[i % 4], text=f"{r_['pct']:.0f}%", textposition='inside', hovertemplate=f"{r_['categoria']}: {usd(r_['valor_usd'])}<extra></extra>"))
        bar.update_layout(barmode='stack', height=130, margin=dict(l=0, r=0, t=0, b=0), xaxis=dict(visible=False), yaxis=dict(visible=False), legend=dict(orientation='h', y=-0.2), paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
        st.plotly_chart(bar, width='stretch', config={'displayModeBar': False})
        st.caption('Acciones y ETF: precios de hoy. Renta fija, oro, bitcoin y efectivo: estado de cuenta Cuenta 1 (data/otros_activos.csv). No incluye lo que tengas fuera de lo cargado. Es una referencia para que veas tu mezcla, no una recomendación.')
    with m2:
        st.markdown('**Peso por sector (sobre toda la cartera)**')
        ps = peso_sector.rename('% de la cartera').reset_index().rename(columns={'sector': 'Sector'})
        st.dataframe(ps, hide_index=True, width='stretch', column_config={'% de la cartera': st.column_config.NumberColumn(format='%.1f%%')})
with tab_res:
    rp.panel(df_all[df_all['cuenta'] == 'Cuenta 1'], df_all[df_all['cuenta'] == 'Cuenta 2'], otros, LOCAL, usd, cls)

@gd.en_disco('precio')
def _macro():
    cm_ = mac.traer('2y')
    if not cm_:
        raise RuntimeError('Yahoo no devolvió los indicadores')
    return cm_

@gd.en_disco('precio')
def _valor_cartera(tickers: tuple[str, ...], cantidades: tuple[float, ...]) -> pd.Series:
    ci = al.traer_cierres(list(tickers), '1y')
    partes = [ci[t] * q for t, q in zip(tickers, cantidades) if t in ci]
    return pd.concat(partes, axis=1).dropna().sum(axis=1) if partes else pd.Series(dtype=float)
MINI_RUEDAS = 60

def _mini(s):
    if s is None or len(s) < 2:
        return None
    v = s[s.index >= s.index[-1] - pd.Timedelta(days=round(MINI_RUEDAS * 365 / 252))]
    return [float(x) for x in v] if len(v) >= 2 else None

def _cambio_txt(v, tipo):
    if v is None or pd.isna(v):
        return None
    return round(v, 2) if tipo == 'tasa' else round(v, 1)
with tab_mac:
    st.markdown('### Macro · ¿hacia dónde va la plata?')
    st.caption('Miedo, tasas, dólar, refugios y activos de riesgo en un solo lugar. Lectura con reglas fijas (sección [macro] de reglas propias), sin IA. yfinance, con demora de unos 15 minutos. Es información para entender el mercado, no una recomendación.')
    try:
        cm = _macro()
    except Exception as e:
        cm = {}
        st.warning(f'No pude traer los indicadores macro ahora: {str(e)[:120]}. Probá «Actualizar precios».')
    if cm:
        rmac = op.cargar_reglas(RAIZ / 'reglas.toml')
        le = mac.lectura(cm, rmac)
        col = {'Huida a refugio': LOSS, 'Mixto': AMBER, 'Apetito por riesgo': GAIN}[le['veredicto']]
        st.markdown(f"""<div style="border-left:6px solid {col};padding:.8rem 1.1rem;background:#fff;margin:.4rem 0 1rem"><div style="font-size:1.5rem;font-weight:800;color:{col}">{le['veredicto']}</div><div style="font-size:.95rem;margin-top:.3rem">{mac.perspectiva(le)}</div><div style="font-size:.9rem;color:{MUTE};margin-top:.4rem"><b>Qué mirar:</b> {mac.QUE_MIRAR[le['veredicto']]}</div></div>""", unsafe_allow_html=True)
        g1, g2 = st.columns([2, 3], gap='large')
        with g1:
            st.markdown(f"**Por qué** · señales de miedo {le['miedo']} · de calma {le['calma']}")
            for lado, txt in le['motivos']:
                st.markdown(f"{('🔴' if lado == 'miedo' else '🟢')} {txt}")
            st.markdown(('🟠 ' if le['curva'] < 0 else '⚪ ') + mac.curva_texto(le['curva']))
        with g2:
            st.markdown('**¿Adónde fue la plata?**')
            opciones = (['Desde el máximo del S&P 500'] if le['caida'] else []) + ['1 semana', '1 mes', '3 meses', '1 año']
            vent = st.radio('Período', opciones, horizontal=True, key='mac_vent', label_visibility='collapsed')
            if vent == 'Desde el máximo del S&P 500':
                fl = mac.flujo(cm, desde=le['caida']['fecha_max'])
                st.caption(f"Desde el {le['caida']['fecha_max']:%d-%m-%Y}, cuando el S&P 500 marcó su máximo del año. Hoy está {le['caida']['dd']:.1f}% abajo.")
            else:
                fl = mac.flujo(cm, n={'1 semana': 5, '1 mes': 21, '3 meses': 63, '1 año': 252}[vent])
            if not fl.empty:
                fl = fl.iloc[::-1]
                fig = go.Figure(go.Bar(x=fl['ret'], y=fl['clave'], orientation='h', marker_color=[GAIN if v > 0 else LOSS for v in fl['ret']], marker_line=dict(color=[INK if r_ == 'refugio' else 'rgba(0,0,0,0)' for r_ in fl['rol']], width=2), text=[f'{v:+.1f}%' for v in fl['ret']], textposition='outside', hovertemplate='%{y}: %{x:+.1f}%<extra></extra>'))
                fig.update_layout(height=max(380, 22 * len(fl)), margin=dict(l=0, r=40, t=6, b=0), plot_bgcolor='#fff', paper_bgcolor='rgba(0,0,0,0)', yaxis=dict(tickfont=dict(size=12)), xaxis=dict(ticksuffix='%', gridcolor='#DCE1E8', zerolinecolor=INK))
                st.plotly_chart(fig, width='stretch', config={'displayModeBar': False})
                st.caption('Verde: entró plata (subió). Rojo: salió (bajó). Con borde oscuro, los refugios (efectivo, bonos del Tesoro, oro, dólar y sectores defensivos).')
        st.divider()
        st.markdown('**Tablero**')
        st.caption('Cada columna dice cuánto cambió el indicador desde ese momento hasta hoy: **Último día** contra el cierre anterior, **Semana** contra hace 7 días, **Mes** contra hace 30 días y **Año** contra hace 12 meses. Todo hasta el último cierre de la bolsa de EE.UU. (bitcoin, oro y petróleo, que operan casi todo el día, se cortan en esa misma fecha). **+** subió, **−** bajó. Si el corto y el largo plazo se contradicen, es un rebote o un retroceso dentro de una tendencia: la columna Lectura lo aclara.')
        tb = mac.tabla(cm)
        for grupo in mac.GRUPOS:
            sub = tb[tb['grupo'] == grupo]
            if sub.empty:
                continue
            filas = []
            for r_ in sub.itertuples():
                ind = mac.POR_CLAVE[r_.clave]
                lee = mac.lectura_plazos(ind, r_.m1, r_.a1, r_.valor, rmac)
                filas.append({'Indicador': r_.nombre, 'Valor': round(r_.valor, 2), 'Último día': _cambio_txt(r_.d1, r_.tipo), 'Semana': _cambio_txt(r_.s1, r_.tipo), 'Mes': _cambio_txt(r_.m1, r_.tipo), 'Año (vs hace 12 meses)': _cambio_txt(r_.a1, r_.tipo), 'Últimos 60 días': _mini(cm.get(r_.clave)), 'Lectura': lee})
            tdf = pd.DataFrame(filas)
            unidad = ' (cambios en puntos de tasa)' if grupo == 'Tasas' else ' (cambios en puntos del índice, no en %: es un nivel, no se acumula)' if grupo == 'Miedo' else ''
            st.markdown(f"<div style='font-weight:700;margin-top:.6rem'>{grupo}{unidad}</div>", unsafe_allow_html=True)
            fmt = '%+.2f' if grupo == 'Tasas' else '%+.1f' if grupo == 'Miedo' else '%+.1f%%'
            col_fn = (lambda v: color(-v) if v is not None and (not pd.isna(v)) else '') if grupo in ('Miedo', 'Tasas') else color
            st.dataframe(tdf.style.map(col_fn, subset=['Último día', 'Semana', 'Mes', 'Año (vs hace 12 meses)']), hide_index=True, width='stretch', column_config={k: st.column_config.NumberColumn(format=fmt) for k in ('Último día', 'Semana', 'Mes', 'Año (vs hace 12 meses)')} | {'Valor': st.column_config.NumberColumn(format='%.2f'), 'Lectura': st.column_config.TextColumn(width='large'), 'Últimos 60 días': st.column_config.LineChartColumn(width='medium', color='auto-inverse' if grupo in ('Miedo', 'Tasas') else 'auto')})
        st.caption('Colores: verde = sube, rojo = baja. En Miedo y Tasas es al revés, porque que suban es mala noticia para las acciones. Bonos: el precio y la tasa van al revés. Si la tasa a 10 años baja, los bonos suben de precio (entra plata). VIX y MOVE son niveles, no acumulados: puede estar en 30 hoy y en 15 en dos semanas. Importa dónde está (VIX: menos de 20 calma, más de 30 miedo alto), y sus cambios se miden en puntos, no en %.')
        st.divider()
        st.markdown('**Comparar: todos arrancan en 100**')
        c1, c2 = st.columns([4, 1])
        elegidos = c1.multiselect('Indicadores', [i['clave'] for i in mac.INDICADORES if i['tipo'] == 'precio' and i['clave'] in cm], default=[k for k in ('S&P 500', 'Bonos largos', 'Oro', 'DXY', 'Bitcoin', 'Efectivo') if k in cm], key='mac_comp')
        per = c2.selectbox('Período', ['1 mes', '3 meses', '6 meses', '1 año', '2 años'], index=1, key='mac_per')
        nr = {'1 mes': 21, '3 meses': 63, '6 meses': 126, '1 año': 252, '2 años': 504}[per]
        if elegidos:
            fig2 = go.Figure()
            ref_s = cm.get('S&P 500')
            inicio = ref_s.index[-min(nr, len(ref_s))] if ref_s is not None else None
            fijos = {'S&P 500': INK, 'Bonos largos': '#3B82C4', 'Oro': '#C9A227', 'DXY': '#6B4E9B', 'Bitcoin': '#E8822A', 'Efectivo': '#8A94A6'}
            extra = ['#2A9D8F', '#B5651D', '#5B7DB1', '#9C6644', '#4F772D', '#7B2CBF']
            for j, k in enumerate(elegidos):
                s_ = cm[k][cm[k].index >= inicio] if inicio is not None else cm[k].iloc[-nr:]
                if s_.empty:
                    continue
                fig2.add_trace(go.Scatter(x=s_.index, y=s_ / float(s_.iloc[0]) * 100, name=k, mode='lines', line=dict(color=fijos.get(k, extra[j % len(extra)]), width=2.2 if k == 'S&P 500' else 1.8), hovertemplate=f'{k}: %{{y:.1f}}<extra></extra>'))
            fig2.add_hline(y=100, line_color=MUTE, line_dash='dot')
            fig2.update_layout(height=420, margin=dict(l=0, r=0, t=10, b=0), plot_bgcolor='#fff', paper_bgcolor='rgba(0,0,0,0)', legend=dict(orientation='h', y=-0.12), hovermode='x unified')
            fig2.update_yaxes(gridcolor='#DCE1E8')
            st.plotly_chart(fig2, width='stretch', config={'displayModeBar': False})
            st.caption('Por encima de 100: ganó desde el inicio del período. Si una línea sube cuando otra baja, la plata pasa de una a la otra. Bitcoin opera también los fines de semana; el resto, solo días hábiles. Oro, petróleo, cobre y plata son contratos de futuros continuos: al cambiar de contrato puede haber un salto chico. Los ETF (bonos, sectores) incluyen dividendos e intereses.')
        st.divider()
        st.markdown('**¿Cómo afecta a tu cartera?**')
        q = base.groupby('ticker')['cantidad'].sum()
        try:
            vc = _valor_cartera(tuple(q.index), tuple((float(x) for x in q.values)))
            sens = mac.sensibilidad(vc, cm) if not vc.empty else []
        except Exception:
            sens = []
        if sens:
            st.dataframe(pd.DataFrame([{'Indicador': x['clave'], 'Relación (-1 a 1)': round(x['corr'], 2), 'Qué quiere decir': mac.corr_texto(x['clave'], x['corr'])} for x in sens]), hide_index=True, width='stretch')
            st.caption('Compara los cambios diarios de tu cartera (acciones y ETF, con las cantidades de hoy) con los de cada indicador en los últimos 3 meses. 1 = se mueven igual; -1 = al revés; cerca de 0 = no tienen que ver. Lo que pasó no asegura lo que va a pasar.')
        else:
            st.info('No pude calcular la relación con tu cartera ahora.')

@gd.en_disco('dia')
def _resultados(tickers: tuple[str, ...]):
    return sm.traer_resultados(list(tickers))
with tab_sem:
    st.markdown('### Semana · ¿opera la bolsa? ¿qué puede mover el mercado?')
    st.caption('Días que abre la bolsa de EE.UU. y noticias con fecha fija: empleo, inflación, tasas de la Reserva Federal, vencimientos de opciones y resultados de tus empresas. Las sorpresas (guerras, declaraciones, quiebras) no se pueden anticipar. Información, no asesoramiento.')
    hoy_s = dt.date.today()
    rango = st.radio('Semana', ['Esta semana', 'Próxima semana', 'Dentro de 2 semanas'], horizontal=True, key='sem_rango', label_visibility='collapsed')
    lun = sm.lunes_de(hoy_s) + dt.timedelta(weeks={'Esta semana': 0, 'Próxima semana': 1, 'Dentro de 2 semanas': 2}[rango])
    try:
        res_ = _resultados(tuple(sorted(set(base['ticker']) | set(wl['ticker']))))
    except Exception:
        res_ = {}
    propios_ = set(base['ticker'])
    dias_ = sm.semana(lun)
    evs_ = sm.eventos(lun, lun + dt.timedelta(days=4), RAIZ / 'data' / 'eventos_macro.csv', res_, propios_)
    tit_ = sm.titulares(dias_, evs_)
    if tit_:
        st.markdown(f'<div style="border-left:6px solid {AMBER};padding:.8rem 1.1rem;background:#fff;margin:.4rem 0 1rem"><div style="font-size:1.1rem;font-weight:800;color:{AMBER}">Lo importante de la semana</div>' + ''.join((f'<div style="margin-top:.3rem">• {t_}</div>' for t_ in tit_)) + '</div>', unsafe_allow_html=True)
    else:
        st.markdown(f'<div style="border-left:6px solid {GAIN};padding:.8rem 1.1rem;background:#fff;margin:.4rem 0 1rem"><b style="color:{GAIN}">Semana normal:</b> sin feriados ni eventos grandes con fecha fija.</div>', unsafe_allow_html=True)
    cols_ = st.columns(5, gap='small')
    COL_ = {'abre': GAIN, 'media': AMBER, 'cerrado': LOSS, 'sin datos': MUTE}
    TXT_ = {'abre': 'Abre', 'media': 'Media jornada', 'cerrado': 'CERRADA', 'sin datos': 'Sin datos'}
    for c_, d_ in zip(cols_, dias_):
        e_dia = [e for e in evs_ if e['fecha'] == d_['fecha']]
        marca = f'border:2px solid {INK};' if d_['fecha'] == hoy_s else 'border:1px solid #DCE1E8;'
        det = f"cierra {d_['cierre']} (NY) · {d_['motivo']}" if d_['estado'] == 'media' else d_['motivo'] if d_['estado'] == 'cerrado' else ''
        items = ''.join((f"""<div style="font-size:.82rem;margin-top:.45rem;line-height:1.3">{('🔴' if e['importancia'] >= 3 else '🟡')} {e['evento']}""" + (f""" <span style="color:{MUTE}">({e['hora']} NY)</span>""" if e['hora'] else '') + (f""" <span style="color:{MUTE}">· {e['detalle']}</span>""" if e['detalle'] else '') + '</div>' for e in e_dia))
        c_.markdown(f"""<div style="background:#fff;{marca}border-top:5px solid {COL_[d_['estado']]};padding:.7rem .8rem;min-height:11rem"><div style="font-weight:800">{sm.fmt(d_['fecha']).capitalize()}</div><div style="font-weight:700;color:{COL_[d_['estado']]}">{TXT_[d_['estado']]}</div><div style="font-size:.82rem;color:{MUTE}">{det}</div>{items}</div>""", unsafe_allow_html=True)
    sin_ver = sm.dias_sin_verificar(RAIZ / 'data' / 'eventos_macro.csv', hoy_s)
    if sin_ver is None or sin_ver > 35:
        st.warning('Las fechas de la Reserva Federal, empleo e inflación no se verifican hace ' + ('más de un mes' if sin_ver is None else f'{sin_ver} días') + ' (o ya no quedan fechas cargadas). Pueden haber cambiado: pedile a Claude «revisá eventos_macro».')
    st.caption('🔴 evento grande · 🟡 evento medio. Horas en hora de Nueva York (NY). Borde oscuro: hoy.')
    st.divider()
    st.markdown('**Próximos 30 días**')
    prox = sm.eventos(hoy_s, hoy_s + dt.timedelta(days=30), RAIZ / 'data' / 'eventos_macro.csv', res_, propios_)
    cierres_ = [d for d in (sm.dia(hoy_s + dt.timedelta(days=i)) for i in range(31)) if d['estado'] in ('cerrado', 'media')]
    filas_ = [{'Fecha': sm.fmt(d['fecha']).capitalize(), 'Qué pasa': 'Bolsa CERRADA' if d['estado'] == 'cerrado' else f"Media jornada (cierra {d['cierre']} NY)", 'Detalle': d['motivo'], '_f': d['fecha'], '_o': 0} for d in cierres_]
    filas_ += [{'Fecha': sm.fmt(e['fecha']).capitalize(), 'Qué pasa': e['evento'] + (f" ({e['hora']} NY)" if e['hora'] else ''), 'Detalle': e['detalle'] or ('Importancia alta' if e['importancia'] >= 3 else 'Importancia media'), '_f': e['fecha'], '_o': 1} for e in prox]
    if filas_:
        tdf_ = pd.DataFrame(sorted(filas_, key=lambda r_: (r_['_f'], r_['_o']))).drop(columns=['_f', '_o'])
        st.dataframe(tdf_, hide_index=True, width='stretch')
    else:
        st.info('No hay feriados ni eventos con fecha fija en los próximos 30 días.')
    st.caption('Resultados de empresas: fechas de yfinance, que no es oficial y a veces falta o está desactualizada: confirmá en la web de la empresa. Eventos de la Reserva Federal, empleo e inflación: archivo data/eventos_macro.csv, verificado en las páginas oficiales; el BLS y la Fed pueden cambiar fechas.')
    with st.expander('¿Qué significa cada evento?'):
        for k_, nom_ in (('tasas', 'Reserva Federal (FOMC)'), ('empleo', 'Informe de empleo'), ('inflacion', 'Inflación (CPI)'), ('opciones', 'Vencimiento de opciones'), ('resultados', 'Resultados de una empresa')):
            st.markdown(f'**{nom_}.** {sm.IMPACTO[k_]}')
        st.markdown('**Media jornada.** La bolsa cierra a las 13:00 hora de Nueva York. Con poco volumen, los precios pueden moverse más y es más difícil operar.')
        st.markdown('**Bolsa cerrada.** No se ejecutan órdenes. Si tenés órdenes pendientes, quedan para la próxima rueda.')
hoy = dt.date.today()
SECTORES_ES = cd_.SECTORES_ES
VER = {'OPORTUNIDAD': '🟢 Oportunidad', 'ESPERA TECNICA': '🟠 Espera técnico', 'ESPERA FUNDAMENTAL': '🟣 Espera fundamental', 'ESPERAR': '🟡 Esperar', 'NO ENTRAR': '🔴 No entrar', 'SIN DATOS': '⚪ Sin datos'}
TIPO = {'valor': 'Por valor', 'momento': 'Por momento', 'valor y momento': 'Por valor y momento', None: '-'}
rn, rv, rm, rp, rf = (reglas['negocio'], reglas['valor'], reglas['margen_analistas'], reglas['precio'], reglas['frenos'])
EXPL = {'ingresos': 'Ingresos: lo que la empresa vende en el año. Si crecen año tras año, el negocio se está expandiendo.', 'ganancia': 'Ganancia: lo que le queda después de pagar todos sus gastos. Si es positiva, el negocio es rentable.', 'activos': 'Activos y pasivos: lo que tiene (activos) contra lo que debe (pasivos). Si tiene más de lo que debe, su patrimonio es positivo y no está en riesgo de quedar en deuda.', 'deuda': f"Caja libre y deuda: la caja libre es la plata que le sobra después de pagar gastos e inversiones. Deuda/EBITDA son los años de ganancia operativa que tardaría en pagar toda su deuda (acá, hasta {rn['deuda_ebitda_max']:g} años). Si genera caja y no está muy endeudada, no depende de pedir prestado.", 'precio': f"P/E proyectado (precio / ganancia esperada): cuántos años de ganancia estás pagando por la acción. Hasta {rv['pe_mercado']:g} (lo que se paga en promedio por el S&P 500) se considera barata; hasta {rv['pe_cara']:g}, razonable; más, cara. Si la ganancia no es de calidad (mucha ganancia en papel o poca caja), no cuenta como barata.", 'margen': f"Precio objetivo de los analistas: el precio al que creen que llegará en unos 12 meses. Si está al menos {rm['upside_min_pct']:g}% por encima del precio de hoy, hay margen de subida. Es una opinión y suele ser optimista.", 'sobrevendida': f"RSI mide qué tan rápido subió o bajó el precio (de 0 a 100). Con {rp['rsi_sobrevendida']} o menos se dice «sobrevendida»: bajó demasiado rápido y suele rebotar. No es una garantía.", 'ruptura': f"Ruptura: el precio supera su máximo de los últimos 3 meses (una «resistencia») con volumen alto, es decir, con {rp['volumen_ruptura']:g} veces más operaciones que lo normal. Suele indicar que puede seguir subiendo.", 'estructura': 'Cambio de estructura: venía bajando haciendo máximos cada vez más bajos. Cuando supera el último de esos máximos, la tendencia bajista se rompió y puede empezar a subir.', 'retroceso': f"Retroceso a soporte: en una tendencia alcista, el precio baja hasta su promedio de 50 días (un «soporte», un piso donde suele frenar) a menos de {rp['zona_pct']:g}% y rebota.", 'tendencia': 'Media de 200 días: el precio promedio de los últimos 200 días. Estar sobre ella indica una tendencia de largo plazo sana. Estar debajo no impide la oportunidad por valor, pero pide más cuidado.', 'papel': f"Ganancia que no es del negocio (o «en papel»): la parte de la ganancia que no es del negocio y no se repite (por ejemplo, la suba de valor de acciones de otras empresas que tiene, como Google con SpaceX y Anthropic). Infla la ganancia y hace parecer barato el PER. 0% = toda la ganancia sale de vender sus productos: es lo ideal. Desde {reglas['calidad']['papel_max_pct']}% se avisa.", 'conversion': f"Le entra en efectivo: la caja que genera la operación contra la ganancia. Si es baja (menos de {reglas['calidad']['conversion_min_pct']}%), parte de lo que gana todavía no se cobró o quedó en inventario.", 'libre': 'Flujo libre: la caja que le queda después de invertir en fábricas, equipos o centros de datos (CAPEX). Negativo = hoy invierte más de lo que genera.', 'escenarios': 'Precio = la ganancia por acción que esperan los analistas para el próximo año (la más baja, el promedio y la más alta) × las veces que se paga la ganancia en el mercado (S&P 500). Si la empresa tiene un riesgo propio, el precio razonable es menor; si crece mucho más que el mercado, puede ser mayor. Es un resultado de supuestos, no una promesa.'}

def aviso_fuentes(fs: list) -> None:
    sec = sorted({f_['ticker'] for f_ in fs if '_fuente' in f_['info'] or '_fuente' in f_['cal'] or '_fuente' in f_['fin']})
    cop = {f_['ticker']: f_['info'].get('_respaldo') or f_['fin'].get('_respaldo') for f_ in fs if f_['ticker'] not in sec and (f_['info'].get('_respaldo') or f_['fin'].get('_respaldo'))}
    if sec:
        st.info(f"Yahoo no respondió para {', '.join(sec)}: sus datos salen de la SEC (balances oficiales) y Nasdaq (estimaciones de analistas). Coinciden con Yahoo en lo importante, pero no tienen «ganancia que no es del negocio» y la ganancia esperada puede diferir hasta un 15%.")
    if cop and dm.COPIA_PRIMERO:
        st.caption(f'Balances y estimaciones: copia del {dt.date.fromisoformat(min(cop.values())):%d-%m-%Y}. Los precios sí son de hoy.')
    elif cop:
        st.info('Yahoo no respondió para ' + ', '.join((f'{t} (copia del {dt.date.fromisoformat(d_):%d-%m})' for t, d_ in cop.items())) + ': se muestran los últimos datos buenos guardados. Los precios sí son de hoy.')

def evaluar_filas(lista: pd.DataFrame) -> tuple[list, list]:
    tks = tuple(lista['ticker'])
    fich = dm.fichas(tks)
    fin_all = dm.estados_financieros(tks)
    cal_all = dm.calidad(tks)
    filas, sin_datos = ([], [])
    for _, w in lista.iterrows():
        f = fich.get(w['ticker'], {})
        if 'hist' not in f:
            sin_datos.append(f"{w['ticker']} ({f.get('error', 'sin datos')})")
            continue
        t_ = op.tecnica(f['hist'], rp['ventana_estructura_ruedas'])
        info = f['info']
        fin = fin_all.get(w['ticker'], {})
        rep = None
        if f.get('reporte') is not None:
            try:
                rep = (pd.Timestamp(f['reporte']).date() - hoy).days
                rep = rep if rep >= 0 else None
            except Exception:
                rep = None
        evd = (dt.date.fromisoformat(w['fecha_evento']) - hoy).days if w['fecha_evento'] else None
        evd = evd if evd is not None and evd >= 0 else None
        cal = op.calidad(info, cal_all.get(w['ticker'], {}), reglas)
        ev = op.evaluar(t_, info, fin, rep, evd, reglas, cal)
        filas.append(dict(ticker=w['ticker'], empresa=info.get('longName') or w['ticker'], nota=w['nota'], t=t_, info=info, fin=fin, ev=ev, cal=cal, rep=rep, evd=evd, evento=w['evento'], veredicto=ev['veredicto']))
    return (filas, sin_datos)
filas, sin_datos = evaluar_filas(wl)
ruta_hist = RAIZ / 'data' / 'oportunidades_historial.csv'
hist_est = pd.read_csv(ruta_hist, dtype=str) if ruta_hist.exists() else pd.DataFrame(columns=['fecha', 'ticker', 'veredicto'])
previas = hist_est[hist_est['fecha'] < hoy.isoformat()]
cambios, fecha_prev = ([], None)
if len(previas):
    fecha_prev = previas['fecha'].max()
    ant = dict(zip(previas[previas['fecha'] == fecha_prev]['ticker'], previas[previas['fecha'] == fecha_prev]['veredicto']))
    cambios = [(f_['ticker'], ant[f_['ticker']], f_['veredicto']) for f_ in filas if f_['ticker'] in ant and ant[f_['ticker']] != f_['veredicto']]
if filas and hoy.isoformat() not in set(hist_est['fecha']):
    try:
        nuevo = pd.DataFrame({'fecha': hoy.isoformat(), 'ticker': [f_['ticker'] for f_ in filas], 'veredicto': [f_['veredicto'] for f_ in filas]})
        pd.concat([hist_est, nuevo], ignore_index=True).to_csv(ruta_hist, index=False)
    except OSError:
        pass

def _milm(x) -> str:
    return 'no disponible' if x is None else f'US$ {n(x / 1000000000.0, 1)} mil millones'
PER_RUBRO = cd_.cargar_per_rubro(RAIZ)

def _rubro(cal: dict) -> tuple[str, dict | None, tuple | None]:
    s = cal.get('sector')
    m = PER_RUBRO.get(s) if s and s != 'Real Estate' else None
    return (cd_.SECTORES_YAHOO_ES.get(s, s or ''), m, op.vs_rubro(cal.get('pe_fwd'), m['mediana'] if m else None, float(reglas['valor']['pe_dudoso'])))

def panel_valor(tk_: str, px: float, cal: dict, kc: str) -> None:
    if cal['alertas']:
        st.warning('⚠ ' + '; '.join((a_[0].upper() + a_[1:] for a_ in cal['alertas'])) + '. Un PER bajo no alcanza para decir que está barata.')
    bf = cal['bpa_fut']
    c1, c2, c3, c4 = st.columns(4, gap='medium')
    with c1:
        st.markdown('**Ganancias (por acción)**')
        met = {'gaap': 'contable', 'normalized': 'ajustada'}.get(str(bf.get('metodo')).lower(), '')
        st.markdown(f"Últimos 12 meses: **{usd(cal['bpa_rep'], 2)}**  \n" + (f"Próximo año fiscal: **{usd(bf.get('medio'), 2)}** (de {n(bf.get('bajo'))} a {n(bf.get('alto'))}; {n(bf.get('analistas'), 0)} analistas{(', ' + met if met else '')})" if bf.get('medio') else 'Próximo año: sin estimaciones') + (f"  \nEstimación en 90 días: **{pct(cal['revision'])}**" if cal['revision'] is not None else ''))
    with c2:
        st.markdown('**Calidad de la ganancia**')
        lin = []
        if cal['papel'] is not None:
            lin.append(f"Ganancia que no es del negocio: **{n(max(cal['papel'], 0), 0)}%** {('⚠' if cal['papel'] > reglas['calidad']['papel_max_pct'] else '✅')}")
        if cal['conversion'] is not None:
            lin.append(f"Le entra en efectivo: **{n(cal['conversion'], 0)}%** {('⚠' if cal['conversion'] < reglas['calidad']['conversion_min_pct'] else '✅')}")
        if cal['libre'] is not None:
            lin.append(f"Flujo libre: **{_milm(cal['libre'])}** (después de invertir {_milm(cal['capex'])})")
        st.markdown('  \n'.join(lin) or 'no disponible')
    with c3:
        st.markdown('**Caja y deuda**')
        if cal['banco']:
            st.markdown('Banco: no se evalúa (su deuda es parte del negocio).')
        else:
            cj, de = (cal['caja'], cal['deuda'])
            st.markdown(f'Caja: **{_milm(cj)}**  \nDeuda: **{_milm(de)}**' + (f'  \nCaja / deuda: **{n(cj / de, 1)} veces**' if cj and de else '') + (f"  \nCorto plazo: tiene {n(cal['liquidez'], 1)} por cada 1 que debe" if cal['liquidez'] else ''))
    with c4:
        st.markdown('**Precio / ganancia (PER)**')
        st.markdown(f"Con la ganancia de 12 meses: **{n(cal['pe_rep'], 1)}**  \n" + (f"Sin la ganancia que no es del negocio: **{n(cal['pe_norm'], 1)}**  \n" if cal['pe_norm'] is not None else '') + f"Con la ganancia esperada: **{n(cal['pe_fwd'], 1)}**  \nMercado (S&P 500): **{n(cal['pe_mercado'], 1)}**" + (lambda r_: f"  \nSu rubro ({r_[0]}): **{n(r_[1]['mediana'], 1)}** → {r_[2][1]}" if r_[1] and r_[2] else '')(_rubro(cal)))
    st.markdown('**Precio según los analistas** (su ganancia esperada × lo que paga el mercado)')
    rv_ = reglas['valor']
    mult = float(rv_['pe_mercado'])
    esc = op.escenarios(bf, mult, px)
    if esc:
        st.dataframe(pd.DataFrame({'Escenario': [e_['escenario'] for e_ in esc], 'Ganancia por acción': [usd(e_['bpa'], 2) for e_ in esc], '× mercado': [n(mult, 1) for _ in esc], '= Precio': [usd(e_['valor']) for e_ in esc], 'Contra hoy': [pct(e_['vs_hoy']) for e_ in esc]}), hide_index=True, width='content')
    else:
        st.caption('Sin estimaciones de ganancia: no se pueden armar escenarios.')
    st.caption(f"Mercado: {n(rv_['pe_mercado'], 1)} veces ({rv_['pe_mercado_fuente']}, {rv_['pe_mercado_fecha']}). Precio de hoy: US$ {n(px)}. {EXPL['escenarios']}" + (f" Datos trimestrales de yfinance hasta el {cal['hasta']}." if cal['hasta'] else ''))
    with st.expander('¿Qué significa cada dato?'):
        for k_ in ('papel', 'conversion', 'libre'):
            st.markdown(f'- {EXPL[k_]}')
        st.markdown('- La «ganancia sin partidas en papel» es un cálculo de Yahoo que no detalla su método: tomalo como alerta, no como dato contable. Un PER bajo con mucha ganancia en papel engaña: Google parecía a 15 veces y sin eso estaba a 27.')
        if PER_RUBRO:
            f_r = max((v_['fecha'] for v_ in PER_RUBRO.values()))
            st.markdown(f'- **Su rubro:** el PER futuro del medio entre las empresas del S&P 500 de su mismo rubro (calculado el {dt.date.fromisoformat(f_r):%d-%m-%Y}, se renueva con la búsqueda semanal). Dentro de un 10% arriba o abajo cuenta como «en línea». Es contexto: una tecnológica a 25 puede ser cara contra el mercado pero barata contra sus pares. Para decir «barata» la app sigue usando el mercado.')

def detalle_op(fo: dict, kc: str, mia: dict | None=None) -> None:
    ev, t_, gp = (fo['ev'], fo['t'], fo['ev']['gp'])
    if mia is not None:
        k_s, txt_s = op.salud(ev, fo['cal'])
        st.markdown(f"### {op.SALUD[k_s]} · {fo['ticker']} · {fo['empresa']}")
        al_ = alerta_t.get(fo['ticker'])
        st.markdown(f"**El negocio hoy:** {txt_s}.  \n**El precio:** {ev['tendencia'][1].lower()}" + (f' · {al.etiqueta(al_)}' if al_ else '') + f".  \n**Tu posición:** compraste a un promedio de US$ {n(mia['precio_promedio'])}; hoy US$ {n(t_['px'])} ({pct(mia['resultado_pct'])}). Pesa {n(mia['peso_pct'], 1)}% de la cartera.")
        cs = op.contraste(k_s, fo['info'], fo['fin'])
        REC = {'strong_buy': 'compra fuerte', 'buy': 'comprar', 'hold': 'mantener', 'sell': 'vender', 'strong_sell': 'venta fuerte'}
        partes_c = [f"analistas: **{REC.get(cs['rec_txt'], cs['rec_txt'])}** ({n(cs['rec'], 1)} en una escala de 1 = compra fuerte a 5 = venta)" if cs['rec'] is not None else 'analistas: sin dato', f"Altman Z: **{n(cs['z'], 1)}** ({('sin riesgo de quiebra' if cs['z'] > 2.99 else 'zona gris' if cs['z'] >= 1.81 else 'riesgo de quiebra')})" if cs['z'] is not None else 'Altman Z: no aplica o sin dato', f"Piotroski: **{cs['f']} de 9** ({('sólida' if cs['f'] >= 7 else 'débil' if cs['f'] <= 3 else 'intermedia')})" if cs['f'] is not None else 'Piotroski: sin dato']
        (st.warning if cs['contradice'] else st.caption)(('⚠ Las otras miradas no coinciden con la salud de arriba: revisá. ' if cs['contradice'] else 'Otras miradas independientes: ') + ' · '.join(partes_c) + '.')
    else:
        st.markdown(f"### {VER[fo['veredicto']]} · {fo['ticker']} · {fo['empresa']}")
        st.markdown(f"{('✅' if ev['fund_ok'] else '❌')} **Fundamental:** {ev['fund_txt']}.  \n{('✅' if ev['tec_ok'] else '❌')} **Técnico:** {ev['tec_txt']}." + (f"  \n⛔ **Frenos:** {'; '.join(ev['frenos'])}." if ev['frenos'] else ''))
        ganar_txt = f"**ganar hasta {gp['ganar']:+.0f}%** (US$ {n(gp['objetivo'])}, precio objetivo de los analistas)" if gp['ganar'] is not None else 'sin precio objetivo de analistas'
        st.markdown(f"Si comprás hoy a **US$ {n(t_['px'])}**: {ganar_txt} · **perder hasta {gp['perder']:.0f}%** (US$ {n(gp['stop'])}, el mínimo de 20 ruedas: si cae debajo, la idea falló).")
    if fo['nota'] or fo['rep'] is not None or fo['evd'] is not None:
        st.caption(' · '.join((x_ for x_ in ('Nota: ' + fo['nota'] if fo['nota'] else '', f"Presenta resultados en {fo['rep']} días" if fo['rep'] is not None else '', f"{fo['evento']} en {fo['evd']} días" if fo['evd'] is not None else '') if x_)))
    st.markdown('#### ¿Está barata de verdad?')
    panel_valor(fo['ticker'], t_['px'], fo['cal'], kc)
    c_n, c_p = st.columns(2, gap='large')
    with c_n:
        st.markdown(f"#### El negocio: {ev['n_ok']} de 6")
        st.markdown('  \n'.join((f"{op.MARCA[p_['estado']]} **{p_['titulo']}.** {p_['detalle']}." for p_ in ev['pruebas'])))
    with c_p:
        st.markdown('#### El precio: señales')
        est_t, det_t = ev['tendencia']
        st.markdown(f'{op.MARCA[est_t]} **Largo plazo.** {det_t}.  \n' + '  \n'.join((f"{('✅' if s_['activa'] else '➖')} **{s_['nombre']}.** {s_['detalle']}." for s_ in ev['senales'])))
    st.caption('✅ cumple · ❌ no cumple · ❔ falta el dato o es sospechoso · ➖ no está activa. Qué mide cada una: «Cómo se lee esta pestaña», arriba de todo.')
    with st.expander('Ver gráfico de precios', expanded=False):
        gf.panel(fo['ticker'], kc)
    with st.expander('Ver análisis completo (analistas, técnico, resultados, salud)', expanded=False):
        an.panel(fo['ticker'], kc)
if a['tipo'] == 'Acción':
    with lugar_valor:
        with st.expander('¿Está barata de verdad? (PER futuro y calidad de la ganancia)', expanded=False):
            fi_ = dm.fichas((elegido,)).get(elegido, {})
            if 'info' in fi_:
                panel_valor(elegido, px, op.calidad(fi_['info'], dm.calidad((elegido,)).get(elegido, {}), reglas), 'det')
            else:
                st.caption('No pude traer los datos ahora.')
COL_FICHA = {'Ticker': st.column_config.TextColumn(pinned=True, width='small'), 'PER futuro': st.column_config.NumberColumn(format='%.1f', help=f"Precio / ganancia esperada. Mercado (S&P 500): {rv['pe_mercado']:g}. Debajo de eso cuenta como barata, si la ganancia es sana."), 'Vs. su rubro': st.column_config.TextColumn(help='PER futuro contra el de las empresas de su mismo rubro en el S&P 500 (la mediana). Negativo: más barata que sus pares. Sirve de contexto: las tecnológicas suelen valer más que el mercado y los bancos menos. La regla de «barata» sigue siendo contra el mercado.'), 'Ganancia': st.column_config.TextColumn(help='¿La ganancia es sostenible? «Revisar»: pierde plata, mucha ganancia que no es del negocio o poca caja.'), 'Largo plazo': st.column_config.TextColumn(help='Alcista: el precio está sobre su media de 200 días. Bajista: está debajo.'), 'Negocio': st.column_config.TextColumn(help='Cuántas de las 6 pruebas del negocio pasa (ingresos, ganancia, activos/pasivos, deuda, precio, margen de analistas).'), 'Ganar hasta': st.column_config.NumberColumn(format='%+.0f%%', help='Cuánto subiría si llega al precio objetivo de los analistas.'), 'Perder hasta': st.column_config.NumberColumn(format='%.0f%%', help='Cuánto bajaría si cae al nivel de salida (el mínimo de las últimas 20 ruedas).'), 'Por qué': st.column_config.TextColumn(width='large'), 'Situación': st.column_config.TextColumn(width='large')}
ORD_VER = {'OPORTUNIDAD': 0, 'ESPERA TECNICA': 1, 'ESPERA FUNDAMENTAL': 2, 'ESPERAR': 3, 'NO ENTRAR': 4, 'SIN DATOS': 5}
ORD_SALUD = {'SANA': 0, 'VIGILAR': 1, 'DEBIL': 2, 'SIN': 3}

def _pe_orden(f_):
    p_ = f_['cal']['pe_fwd']
    return (p_ is None or p_ <= 0, p_ or 0)
AYUDA_ENTRADA = 'Mejor = primero el veredicto (Oportunidad, Espera técnico, Espera fundamental, Esperar, No entrar), después más pruebas del negocio, más para ganar según los analistas y PER futuro más bajo.'

def ordenar(fs: list, clave: str, modos: list[str], mejor, extra: dict | None=None, ayuda: str=AYUDA_ENTRADA) -> list:
    modo = st.segmented_control('Ordenar por', modos, default=modos[0], key=f'orden_{clave}', selection_mode='single', help=ayuda) or modos[0]
    sin = [f_ for f_ in fs if f_['ev'].get('sin_datos')]
    con = [f_ for f_ in fs if not f_['ev'].get('sin_datos')]
    if modo == 'Mejor a peor':
        con.sort(key=mejor)
    elif modo == 'Peor a mejor':
        con.sort(key=mejor, reverse=True)
    elif modo == 'A-Z':
        con.sort(key=lambda f_: f_['ticker'])
    elif modo == 'Más barata':
        con.sort(key=_pe_orden)
    elif modo == 'Más para ganar':
        con.sort(key=lambda f_: -(f_['ev']['gp']['ganar'] if f_['ev']['gp']['ganar'] is not None else -1000000000.0))
    elif extra and modo in extra:
        con.sort(key=extra[modo])
    return con + sin

def _mejor_entrada(f_):
    g_ = f_['ev']['gp']['ganar']
    return (ORD_VER.get(f_['veredicto'], 9), -f_['ev']['n_ok'], -(g_ if g_ is not None else -1000000000.0), _pe_orden(f_), f_['ticker'])

def _comunes(fs: list, cartera: bool=False) -> dict:
    return {'Negocio': [f"{op.n_negocio(f_['ev'])} de 4" if cartera else f"{f_['ev']['n_ok']} de 6" for f_ in fs], 'Ganancia': ['⚠ Revisar' if f_['cal']['alertas'] else '✅ Sana' if f_['cal']['papel'] is not None else '-' for f_ in fs], 'PER futuro': [f_['cal']['pe_fwd'] for f_ in fs], 'Vs. su rubro': [(lambda r_: f"{r_[2][0]:+.0f}% ({r_[0]} {n(r_[1]['mediana'], 1)})" if r_[2] else '-')(_rubro(f_['cal'])) for f_ in fs], 'Largo plazo': ['⬆ Alcista' if f_['ev']['tendencia'][0] == op.OK else '⬇ Bajista' if f_['ev']['tendencia'][0] == op.NO else '-' for f_ in fs]}
with tab_opo:
    with st.expander('Cómo se lee esta pestaña (reglas y conceptos, en simple)'):
        st.markdown(f"<div class='look'><h4>Un mismo análisis para todo</h4>\n<div class='it'>Cada acción se mira igual: <b>el negocio</b> (6 pruebas), <b>¿está barata de verdad?</b> (ganancia por acción, calidad de la ganancia, caja y deuda, PER) y <b>el precio</b> (tendencia y señales).</div>\n<div class='it'><b>Tu cartera</b> lo lee como salud, con las 4 pruebas que miden la empresa (ingresos, ganancia, activos/pasivos, deuda) y la calidad de la ganancia: 🟢 <b>Sana</b> (pasa todo) · 🟠 <b>Vigilar</b> (falla una prueba, la ganancia es de poca calidad o el precio está caro) · 🔴 <b>Débil</b> (no gana plata, vive de deuda o falla 2 o más). Precio razonable y margen de analistas no cuentan: sirven para decidir si comprar, no para medir la empresa. La tendencia del precio se muestra aparte: una buena empresa puede estar bajando.</div>\n<div class='it'><b>Recomendadas y tu lista</b> lo leen como entrada. Fundamental (qué comprar): el negocio pasa al menos {rn['pruebas_minimas']} de 6 pruebas (sin fallar en activos/pasivos ni en deuda), no está cara, y está barata o los analistas ven margen. Técnico (cuándo): hay una señal de precio; si la tendencia es bajista, tiene que ser de giro (ruptura o cambio de estructura).</div>\n<div class='it'>🟢 <b>Oportunidad</b>: los dos se cumplen y nada frena · 🟠 <b>Espera técnico</b>: buena y barata, falta la señal de precio · 🟣 <b>Espera fundamental</b>: hay señal pero el negocio no convence (especulativo) · 🟡 <b>Esperar</b>: sin motivo todavía o algo frena · 🔴 <b>No entrar</b>: negocio débil y sin señal.</div></div>", unsafe_allow_html=True)
        st.markdown('**Las 6 pruebas del negocio**')
        for k_ in ('ingresos', 'ganancia', 'activos', 'deuda', 'precio', 'margen'):
            st.markdown(f'- {EXPL[k_]}')
        st.markdown('**¿Está barata de verdad?**')
        for k_ in ('papel', 'conversion', 'libre', 'escenarios'):
            st.markdown(f'- {EXPL[k_]}')
        st.markdown('**El precio: señales**')
        for k_ in ('sobrevendida', 'ruptura', 'estructura', 'retroceso', 'tendencia'):
            st.markdown(f'- {EXPL[k_]}')
        st.markdown(f"**Frenos** (solo para entrar): resultados o un evento a {rf['dias_sin_entrar']} días o menos; RSI de {rf['rsi_freno']} o más; «ganar hasta» (al precio objetivo de los analistas) menor a {rf['ganar_vs_perder_min']:g} veces «perder hasta» (al mínimo de 20 ruedas).")
        st.markdown('**Control de errores (columna «Contraste»)**: la salud se compara con 3 miradas que no dependen de estas reglas. **Analistas**: calificación promedio de Wall Street (1 = compra fuerte, 5 = venta). **Altman Z**: fórmula de 1968 que mide el riesgo de quiebra (más de 3 = sin riesgo, menos de 1,8 = riesgo; no se usa en bancos). **Piotroski F**: 9 controles de solidez del negocio (7 o más = sólida, 3 o menos = débil). Si la app dice «Débil» y 2 de esas miradas dicen sana (o al revés), aparece «⚠ Revisar».')
        st.caption('Todos los umbrales se cambian en reglas propias. Es información, no una recomendación de compra o venta.')
    st.markdown('### Tu cartera: ¿cómo están tus empresas hoy?')
    tk_car = tuple(sorted(df.loc[df['tipo'] == 'Acción', 'ticker'].unique()))
    filas_car, sin_car = evaluar_filas(pd.DataFrame({'ticker': tk_car, 'nota': '', 'evento': '', 'fecha_evento': ''})) if tk_car else ([], [])
    if sin_car:
        st.warning('Sin datos para: ' + ', '.join(sin_car))
    aviso_fuentes(filas_car)
    if filas_car:
        sal = {f_['ticker']: op.salud(f_['ev'], f_['cal']) for f_ in filas_car}
        cnt_s = {k: sum((1 for v in sal.values() if v[0] == k)) for k in op.SALUD}
        st.markdown(f"**{cnt_s['SANA']} sanas · {cnt_s['VIGILAR']} para vigilar · {cnt_s['DEBIL']} débiles**" + (f" · {cnt_s['SIN']} sin datos" if cnt_s['SIN'] else '') + f' (de {len(filas_car)} acciones; los ETF no se analizan así)')
        peso_t = dict(zip(tk['ticker'], tk['valor']))
        filas_car = ordenar(filas_car, 'car', ['Peor a mejor', 'Mejor a peor', 'A-Z', 'Más barata', 'Más peso'], mejor=lambda f_: (ORD_SALUD[sal[f_['ticker']][0]], -op.n_negocio(f_['ev']), len(f_['cal']['alertas']), _pe_orden(f_), f_['ticker']), extra={'Más peso': lambda f_: -peso_t.get(f_['ticker'], 0)}, ayuda='Mejor = primero la salud (Sana, Vigilar, Débil), después más pruebas del negocio, menos problemas en la ganancia y PER futuro más bajo. «Peor a mejor» deja arriba lo que conviene revisar. «Más peso»: lo que más pesa en tu cartera.')
        dcar = pd.DataFrame({'Ticker': [f_['ticker'] for f_ in filas_car], 'Empresa': [f_['empresa'] for f_ in filas_car], 'Salud': [op.SALUD[sal[f_['ticker']][0]] for f_ in filas_car], **_comunes(filas_car, cartera=True), 'Contraste': [op.contraste(sal[f_['ticker']][0], f_['info'], f_['fin'])['texto'] for f_ in filas_car], 'Alerta': [al.etiqueta(alerta_t[f_['ticker']]) if f_['ticker'] in alerta_t else '' for f_ in filas_car], 'Situación': [sal[f_['ticker']][1] for f_ in filas_car]})
        st.dataframe(dcar, hide_index=True, width='stretch', height=40 + 35 * len(dcar), column_config={**COL_FICHA, 'Salud': st.column_config.TextColumn(help='Sana, Vigilar o Débil: ver «Cómo se lee esta pestaña».'), 'Alerta': st.column_config.TextColumn(width='medium', help='La misma alerta de Posiciones.'), 'Contraste': st.column_config.TextColumn(help='Control de errores: compara la salud con 3 miradas independientes (analistas, Altman Z y Piotroski F). «Revisar» = la mayoría dice lo contrario: puede haber un error en las reglas o en los datos.')})
        n_rev = [f_['ticker'] for f_ in filas_car if op.contraste(sal[f_['ticker']][0], f_['info'], f_['fin'])['contradice']]
        if n_rev:
            st.warning('⚠ Las miradas independientes contradicen la salud de: ' + ', '.join(n_rev) + '. Abrí su ficha y revisalo (o avisame: puede ser un error de las reglas).')
        el_car = st.selectbox('Ver la ficha de una acción de tu cartera', [f_['ticker'] for f_ in filas_car], key='sel_car', format_func=lambda x: f"{x} · {[f_['empresa'] for f_ in filas_car if f_['ticker'] == x][0]}")
        detalle_op([f_ for f_ in filas_car if f_['ticker'] == el_car][0], 'car', cx.consolidar(df, el_car))
    st.divider()
    st.markdown('### Recomendadas por rubro')
    rb = reglas['busqueda']
    ruta_cand, ruta_cand_hist = (RAIZ / 'data' / 'candidatas.csv', RAIZ / 'data' / 'candidatas_historial.csv')
    st.markdown(f"Empresas que **no tenés** y que son **buenas y baratas**: negocio sano, ganancia de calidad y PER futuro debajo del mercado. Las mejores {rb.get('max_por_sector', 2)} de cada rubro del S&P 500. **Nada se agrega solo:** vos elegís.")
    with st.expander('Cómo se eligen (el embudo)'):
        st.markdown(f"1. **Tamaño:** empresas del S&P 500 de todos los rubros, con valor de mercado desde US$ {rb['capitalizacion_min_millones'] / 1000:g} mil millones.\n2. **Filtros básicos:** gana plata, genera caja libre, PER futuro entre {rv['pe_dudoso']:g} y {rv['pe_mercado']:g} (el del mercado), al menos {rm['analistas_minimos']} analistas, y beta de {rb['beta_max']:g} o menos (tu perfil moderado: se dejan afuera las que se mueven mucho más que el mercado).\n3. **Buenas y baratas:** negocio sano, barata y ganancia de calidad. No hace falta la señal técnica: si falta, salen como «Espera técnico».\n4. **Por rubro:** de cada sector, primero las que ya tienen señal de precio, después las que pasan más pruebas y las más baratas. Hasta {rb['max_candidatas']} en total.")
        st.caption('Se cambia en reglas propias, sección [busqueda]. La búsqueda consulta unas 500 empresas: después Yahoo puede tardar unos minutos en volver a dar precios.')
    hc = pd.read_csv(ruta_cand_hist, dtype=str) if ruta_cand_hist.exists() else pd.DataFrame(columns=['fecha', 'ticker'])
    cands = pd.read_csv(ruta_cand, dtype=str).fillna('') if ruta_cand.exists() else pd.DataFrame()
    ult = cd_.ultima_busqueda(RAIZ)
    toca = ult is None or (hoy - ult).days >= rb['dias_entre_busquedas']
    cb1, cb2 = st.columns([1, 3])
    lanzar = cb1.button('Buscar ahora' if toca else 'Buscar de nuevo', type='primary' if toca else 'secondary', key='buscar_cand') if LOCAL else False
    cb2.caption('Última búsqueda: ' + (f'{ult:%d-%m-%Y} (hace {(hoy - ult).days} días)' if ult else 'todavía no hiciste ninguna') + ('. Toca buscar: pasó una semana.' if toca and ult else '. Tarda unos minutos.'))
    if lanzar:
        excluir = set(df['ticker']) | set(wl['ticker'])
        with st.status('Buscando…', expanded=True) as est_busq:
            try:
                _, cnt_b, _ = cd_.buscar_y_guardar(RAIZ, reglas, excluir, progreso=st.write)
                st.session_state['embudo'] = cnt_b
                est_busq.update(label='Búsqueda terminada', state='complete')
                st.rerun()
            except Exception as e:
                est_busq.update(label='No pude completar la búsqueda', state='error')
                st.error(f'Falló la búsqueda ({str(e)[:120]}). Revisá la conexión y probá de nuevo en unos minutos.')
    emb = st.session_state.get('embudo')
    if emb:
        st.info(f"Embudo: {emb['universo']} empresas → {emb['basicos']} pasan los filtros básicos → {emb['oportunidad']} son buenas y baratas → {emb['elegidas']} elegidas por rubro.")
    if len(cands):
        previas_c = set(hc[hc['fecha'] < cands['fecha'].iloc[0]]['ticker'])
        filas_c, sin_c = evaluar_filas(pd.DataFrame({'ticker': cands['ticker'], 'nota': '', 'evento': '', 'fecha_evento': ''}))
        sec_c = dict(zip(cands['ticker'], cands['sector']))
        if sin_c:
            st.warning('Sin datos para: ' + ', '.join(sin_c))
        aviso_fuentes(filas_c)
        if filas_c:
            rubro = lambda t: SECTORES_ES.get(sec_c.get(t, ''), sec_c.get(t, ''))
            pos_c = list(cands['ticker'])
            filas_c = ordenar(filas_c, 'cand', ['Por rubro', 'Mejor a peor', 'Peor a mejor', 'A-Z', 'Más barata', 'Más para ganar'], mejor=_mejor_entrada, extra={'Por rubro': lambda f_: (rubro(f_['ticker']), pos_c.index(f_['ticker']))})
            dc_ = pd.DataFrame({'Rubro': [rubro(f_['ticker']) for f_ in filas_c], 'Ticker': [f_['ticker'] for f_ in filas_c], 'Empresa': [f_['empresa'] for f_ in filas_c], 'Veredicto ahora': [VER[f_['veredicto']] for f_ in filas_c], **_comunes(filas_c), 'Ganar hasta': [f_['ev']['gp']['ganar'] for f_ in filas_c], 'Perder hasta': [f_['ev']['gp']['perder'] for f_ in filas_c], 'Novedad': ['Ya salía antes' if f_['ticker'] in previas_c else 'Nueva' for f_ in filas_c], 'Por qué': [f_['ev']['motivo'] for f_ in filas_c]})
            st.dataframe(dc_, hide_index=True, width='stretch', height=40 + 35 * len(dc_), column_config={**COL_FICHA, 'Rubro': st.column_config.TextColumn(pinned=True), 'Veredicto ahora': st.column_config.TextColumn(help='Se recalcula cada vez que abrís la plataforma.')})
            el_c = st.selectbox('Ver la ficha de una recomendada', [f_['ticker'] for f_ in filas_c], key='sel_cand', format_func=lambda x: f"{rubro(x)} · {x} · {[f_['empresa'] for f_ in filas_c if f_['ticker'] == x][0]}")
            detalle_op([f_ for f_ in filas_c if f_['ticker'] == el_c][0], 'cand')
            st.caption('Para seguir una, agregá su ticker a data\\watchlist.csv (una fila: ticker, grupo, nota, nivel_manual, evento, fecha_evento).')
    elif ult is not None:
        st.warning('La última búsqueda no encontró ninguna empresa buena y barata. Probá de nuevo en una semana.')
    filas_w = [f_ for f_ in filas if f_['ticker'] not in set(tk_car)]
    st.divider()
    with st.expander(f'Tu lista de seguimiento ({len(filas_w)} acciones que no tenés, de data\\watchlist.csv)'):
        if sin_datos:
            st.warning('Sin datos para: ' + ', '.join(sin_datos))
        if filas_w:
            filas_w = ordenar(filas_w, 'lista', ['Mejor a peor', 'Peor a mejor', 'A-Z', 'Más barata', 'Más para ganar'], mejor=_mejor_entrada)
            if cambios:
                st.caption(f'Cambios desde el {fecha_prev}: ' + '; '.join((f'{a_} pasó de {(VER.get(b_, b_)[2:].lower() if b_ in VER else b_.lower())} a {VER.get(c_, c_)[2:].lower()}' for a_, b_, c_ in cambios)) + '.')
            d1 = pd.DataFrame({'Ticker': [f_['ticker'] for f_ in filas_w], 'Empresa': [f_['empresa'] for f_ in filas_w], 'Veredicto': [VER[f_['veredicto']] for f_ in filas_w], **_comunes(filas_w), 'Ganar hasta': [f_['ev']['gp']['ganar'] for f_ in filas_w], 'Perder hasta': [f_['ev']['gp']['perder'] for f_ in filas_w], 'Por qué': [f_['ev']['motivo'] for f_ in filas_w]})
            st.dataframe(d1, hide_index=True, width='stretch', height=40 + 35 * len(d1), column_config=COL_FICHA)
            elegido_o = st.selectbox('Ver la ficha de una acción de tu lista', [f_['ticker'] for f_ in filas_w], key='sel_opo', format_func=lambda x: f"{x} · {[f_['empresa'] for f_ in filas_w if f_['ticker'] == x][0]}")
            detalle_op([f_ for f_ in filas_w if f_['ticker'] == elegido_o][0], 'opo')
st.caption('Información, no asesoramiento financiero. Fuente: yfinance (no oficial). Un dato que no se pueda obtener figura como «no disponible» o «No verificado». Cálculos técnicos, fundamentales y de riesgo: librería trading_skills (MIT) y reglas propias.')

def _tareas_precarga():
    b = cx.cargar_posiciones(RAIZ / 'data' / 'posiciones.csv')
    tod = tuple(sorted(b['ticker'].unique()))
    w_ = pd.read_csv(RAIZ / 'data' / 'watchlist.csv', dtype=str).fillna('')
    rc = RAIZ / 'data' / 'candidatas.csv'
    c_ = list(pd.read_csv(rc, dtype=str)['ticker']) if rc.exists() else []
    yield (lambda: _alertas(tod))
    yield _macro
    q_ = b.groupby('ticker')['cantidad'].sum()
    yield (lambda: _valor_cartera(tuple(q_.index), tuple((float(x) for x in q_.values))))
    yield (lambda: _resultados(tuple(sorted(set(b['ticker']) | set(w_['ticker'])))))
    for t in tod:
        yield (lambda t=t: gf.datos_grafico(t, 'D'))
        yield (lambda t=t: an.datos(t))
        yield (lambda t=t: dm.tecnico(t))
        yield (lambda t=t: dm.fundamental(t))
        yield (lambda t=t: dm.riesgo(t))
        fs_ = b.loc[b['ticker'] == t, 'fecha_compra'].dropna()
        f_c = fs_.min().date() if len(fs_) else None
        if f_c:
            yield (lambda t=t, f_c=f_c: dm.desde_compra(t, f_c.isoformat()))
    acciones = list(dict.fromkeys(list(b.loc[b['tipo'] == 'Acción', 'ticker']) + list(w_['ticker']) + c_))
    for t in acciones:
        yield (lambda t=t: dm.fichas((t,)))
        yield (lambda t=t: dm.estados_financieros((t,)))
        yield (lambda t=t: dm.calidad((t,)))
        if t not in tod:
            yield (lambda t=t: gf.datos_grafico(t, 'D'))
            yield (lambda t=t: an.datos(t))

@st.cache_resource
def _arrancar_precarga():
    import threading
    hilo = threading.Thread(target=gd.precargar, args=(_tareas_precarga,), daemon=True, name='precarga')
    hilo.start()
    return hilo
if os.environ.get('MI_CARTERA_PRECARGA', '1') != '0':
    _arrancar_precarga()
