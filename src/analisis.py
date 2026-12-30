from __future__ import annotations
import datetime as dt
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf
import guardado as gd
INK, GAIN, LOSS, AMBER, MUTE = ('#14213D', '#0F8B6D', '#D64550', '#C77D0A', '#6B7689')
ND = 'no disponible'

def _intentar(f, defecto=None):
    try:
        v = f()
        return defecto if v is None else v
    except Exception:
        return defecto

@gd.en_disco('hora', bueno=lambda d: bool(d['info']) and (not d['hist'].empty))
def datos(ticker: str) -> dict:
    t = yf.Ticker(ticker)
    info = _intentar(lambda: t.info, {})
    return {'info': info, 'objetivos': _intentar(lambda: t.analyst_price_targets, {}), 'recs': _intentar(lambda: t.recommendations, pd.DataFrame()), 'trim': _intentar(lambda: t.quarterly_income_stmt, pd.DataFrame()), 'anual': _intentar(lambda: t.income_stmt, pd.DataFrame()), 'balance': _intentar(lambda: t.quarterly_balance_sheet, pd.DataFrame()), 'fechas': _intentar(lambda: t.earnings_dates, pd.DataFrame()), 'est_ganancia': _intentar(lambda: t.earnings_estimate, pd.DataFrame()), 'est_ventas': _intentar(lambda: t.revenue_estimate, pd.DataFrame()), 'hist': _intentar(lambda: t.history(period='2y', auto_adjust=False).dropna(subset=['Close']), pd.DataFrame())}

def votos_tecnicos(h: pd.DataFrame) -> dict:
    if h is None or len(h) < 30:
        return {'medias': [], 'osc': []}
    c, hi, lo = (h['Close'], h['High'], h['Low'])
    px = float(c.iloc[-1])
    medias = []
    for n in (10, 20, 50, 100, 200):
        if len(c) >= n:
            m = float(c.tail(n).mean())
            medias.append((f'Media de {n} días', 'compra' if px > m else 'venta', f"precio {('sobre' if px > m else 'bajo')} su media (${m:,.2f})"))
    for n in (20, 50):
        e = float(c.ewm(span=n, adjust=False).mean().iloc[-1])
        medias.append((f'Media ponderada {n}', 'compra' if px > e else 'venta', f"precio {('sobre' if px > e else 'bajo')} su media (${e:,.2f})"))
    osc = []
    d = c.diff()
    up, dn = (d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(), (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean())
    rsi = float(100 - 100 / (1 + up.iloc[-1] / dn.iloc[-1])) if dn.iloc[-1] else 100.0
    osc.append(('RSI (fuerza reciente)', 'compra' if rsi < 30 else 'venta' if rsi > 70 else 'neutral', f'{rsi:.0f} (menos de 30 = bajó mucho; más de 70 = subió mucho)'))
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    hist_macd = float((macd - macd.ewm(span=9, adjust=False).mean()).iloc[-1])
    osc.append(('MACD (fuerza de la tendencia)', 'compra' if hist_macd > 0 else 'venta', 'la fuerza compradora sube' if hist_macd > 0 else 'la fuerza vendedora domina'))
    k = float(100 * (c.iloc[-1] - lo.tail(14).min()) / (hi.tail(14).max() - lo.tail(14).min() or 1))
    osc.append(('Estocástico', 'compra' if k < 20 else 'venta' if k > 80 else 'neutral', f'{k:.0f} (menos de 20 = zona baja; más de 80 = zona alta)'))
    tp = (hi + lo + c) / 3
    cci = float((tp.iloc[-1] - tp.tail(20).mean()) / (0.015 * (tp.tail(20) - tp.tail(20).mean()).abs().mean() or 1))
    osc.append(('CCI', 'compra' if cci < -100 else 'venta' if cci > 100 else 'neutral', f'{cci:.0f} (menos de −100 = muy bajo; más de 100 = muy alto)'))
    mom = float(c.iloc[-1] - c.iloc[-11])
    osc.append(('Momentum (10 días)', 'compra' if mom > 0 else 'venta', f"{('subió' if mom > 0 else 'bajó')} ${abs(mom):,.2f} en 10 ruedas"))
    wr = float(-100 * (hi.tail(14).max() - c.iloc[-1]) / (hi.tail(14).max() - lo.tail(14).min() or 1))
    osc.append(('Williams %R', 'compra' if wr < -80 else 'venta' if wr > -20 else 'neutral', f'{wr:.0f} (menos de −80 = zona baja; más de −20 = zona alta)'))
    return {'medias': medias, 'osc': osc}

def etiqueta_votos(lista: list) -> tuple[str, int, int, int]:
    a = sum((1 for _, v, _ in lista if v == 'compra'))
    b = sum((1 for _, v, _ in lista if v == 'venta'))
    n = len(lista) - a - b
    if not lista:
        return (ND, 0, 0, 0)
    r = (a - b) / len(lista)
    return ('Compra fuerte' if r >= 0.6 else 'Compra' if r >= 0.2 else 'Venta fuerte' if r <= -0.6 else 'Venta' if r <= -0.2 else 'Neutral', a, n, b)

def calificacion(recs: pd.DataFrame) -> dict | None:
    if recs is None or recs.empty:
        return None
    r = recs.iloc[0]
    sb, b, h, s, ss = (int(r.get(k, 0)) for k in ('strongBuy', 'buy', 'hold', 'sell', 'strongSell'))
    tot = sb + b + h + s + ss
    if not tot:
        return None
    score = (2 * sb + b - s - 2 * ss) / tot
    return {'sb': sb, 'b': b, 'h': h, 's': s, 'ss': ss, 'tot': tot, 'pct_compra': (sb + b) / tot * 100, 'etq': 'Compra fuerte' if score >= 1.3 else 'Compra' if score >= 0.35 else 'Venta' if score <= -0.35 else 'Mantener'}

def _fmt(x, dec=2, pre='$'):
    return ND if x is None or pd.isna(x) else f'{pre}{x:,.{dec}f}'
MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']

def _mes(x) -> str:
    return f'{MESES[x.month - 1]} {x.year}'

def _mm(x):
    if x is None or pd.isna(x):
        return ND
    a = abs(x)
    s = f'{a / 1000000000000.0:.2f} billones' if a >= 1000000000000.0 else f'{a / 1000000000.0:,.1f} mil millones' if a >= 1000000000.0 else f'{a / 1000000.0:,.0f} millones'
    return ('−' if x < 0 else '') + 'US$ ' + s

def _fila(df: pd.DataFrame, nombres: tuple[str, ...]):
    if df is None or df.empty:
        return None
    for n in nombres:
        if n in df.index:
            return df.loc[n]
    return None

def _grafico_objetivos(h: pd.DataFrame, px: float, o: dict) -> go.Figure:
    hh = h.tail(500)
    hoy = hh.index[-1].tz_localize(None) if hh.index.tz is not None else hh.index[-1]
    fin = hoy + pd.Timedelta(days=365)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=hh.index.tz_localize(None) if hh.index.tz is not None else hh.index, y=hh['Close'], name='Precio (últimos 2 años)', line=dict(color=INK, width=2)))
    for clave, nom, col in (('high', 'Más optimista', GAIN), ('mean', 'Promedio', AMBER), ('low', 'Más pesimista', LOSS)):
        if o.get(clave):
            fig.add_trace(go.Scatter(x=[hoy, fin], y=[px, o[clave]], name=f'{nom}: {_fmt(o[clave])} ({(o[clave] / px - 1) * 100:+.0f}%)', mode='lines+markers', line=dict(color=col, width=2, dash='dot'), marker=dict(size=[0, 9])))
    if o.get('high') and o.get('low'):
        fig.add_trace(go.Scatter(x=[hoy, fin, fin], y=[px, o['high'], o['low']], fill='toself', fillcolor='rgba(15,139,109,0.08)', line=dict(width=0), showlegend=False, hoverinfo='skip'))
    fig.update_layout(height=340, margin=dict(l=0, r=0, t=10, b=0), plot_bgcolor='#fff', paper_bgcolor='rgba(0,0,0,0)', legend=dict(orientation='h', y=1.12), font=dict(family='Plus Jakarta Sans, system-ui, sans-serif'))
    fig.update_yaxes(gridcolor='#DCE1E8', tickprefix='$')
    fig.update_xaxes(gridcolor='#EEF1F5')
    return fig

def panel(ticker: str, clave: str, es_etf: bool=False) -> None:
    d = datos(ticker)
    info, h = (d['info'], d['hist'])
    vt = votos_tecnicos(h)
    px = float(h['Close'].iloc[-1]) if not h.empty else None
    cal, obj = (calificacion(d['recs']), d['objetivos'] or {})
    tabs = st.tabs(['Resumen', 'Analistas', 'Técnico', 'Resultados', 'Salud y valuación'])
    with tabs[0]:
        frases = []
        rg, pm = (info.get('revenueGrowth'), info.get('profitMargins'))
        tr0 = _fila(d['trim'], ('Total Revenue', 'Operating Revenue'))
        if tr0 is not None and len(tr0.dropna()) >= 5:
            tr0 = tr0.dropna().sort_index()
            rg = float(tr0.iloc[-1] / tr0.iloc[-5] - 1)
        if not es_etf and rg is not None:
            frases.append(f"**Negocio:** las ventas del último trimestre {('crecieron' if rg >= 0 else 'cayeron')} {abs(rg) * 100:.0f}% frente al mismo trimestre del año anterior" + (f' y le queda {pm * 100:.0f}% de lo que vende como ganancia.' if pm is not None else '.'))
        if cal and obj.get('mean') and px:
            frases.append(f"**Analistas:** {cal['tot']} analistas la siguen y {cal['pct_compra']:.0f}% recomienda comprar (opinión general: {cal['etq'].lower()}). Su precio objetivo promedio a un año es {_fmt(obj['mean'])}, {(obj['mean'] / px - 1) * 100:+.0f}% frente a hoy.")
        todos = vt['medias'] + vt['osc']
        if todos:
            etq, a, n, b = etiqueta_votos(todos)
            frases.append(f'**Técnico:** de {len(todos)} indicadores, {a} apuntan a comprar, {n} están neutrales y {b} a vender (lectura: {etq.lower()}).')
        deuda, caja = (info.get('totalDebt'), info.get('totalCash'))
        banco = info.get('sector') == 'Financial Services'
        if not es_etf and (not banco) and (deuda is not None) and (caja is not None):
            frases.append(f'**Deuda:** tiene {_mm(caja)} en caja y debe {_mm(deuda)}' + (' (más caja que deuda).' if caja >= deuda else '.'))
        if not frases:
            st.info('Para este instrumento no hay datos de análisis en la fuente (suele pasar con ETF). Mirá la pestaña Técnico.')
        for f in frases:
            st.markdown(f'- {f}')
        st.caption('Resumen automático con datos de yfinance. Es información para que entiendas el panorama, no una recomendación de compra o venta.')
    with tabs[1]:
        if not cal and (not obj):
            st.info('No hay datos de analistas para este instrumento.')
        if cal:
            st.markdown(f"**Calificación de los analistas: {cal['etq']}** ({cal['tot']} analistas, últimos meses)")
            fig = go.Figure(go.Bar(y=['Compra fuerte', 'Compra', 'Mantener', 'Venta', 'Venta fuerte'], x=[cal['sb'], cal['b'], cal['h'], cal['s'], cal['ss']], orientation='h', marker_color=[GAIN, '#5BB89F', MUTE, '#E48A92', LOSS], text=[cal['sb'], cal['b'], cal['h'], cal['s'], cal['ss']], textposition='outside'))
            fig.update_layout(height=230, margin=dict(l=0, r=20, t=5, b=0), plot_bgcolor='#fff', paper_bgcolor='rgba(0,0,0,0)', yaxis=dict(autorange='reversed'))
            fig.update_xaxes(visible=False)
            st.plotly_chart(fig, width='stretch', config={'displayModeBar': False}, key=f'{clave}_cal')
            st.caption('Cada analista de un banco o consultora califica la acción. «Mantener» significa que no ven razón para comprar ni vender.')
        if obj.get('mean') and px:
            st.markdown(f"**Precio objetivo a 12 meses: {_fmt(obj['mean'])}** ({(obj['mean'] / px - 1) * 100:+.1f}% frente a hoy, {_fmt(px)})")
            st.plotly_chart(_grafico_objetivos(h, px, obj), width='stretch', config={'displayModeBar': False}, key=f'{clave}_obj')
            st.caption(f"El más pesimista ve {_fmt(obj.get('low'))} ({(obj['low'] / px - 1) * 100:+.0f}%) y el más optimista {_fmt(obj.get('high'))} ({(obj['high'] / px - 1) * 100:+.0f}%). Cuanto más separados están, más desacuerdo hay. Los analistas suelen ser optimistas: tomalo como referencia, no como promesa.")
    with tabs[2]:
        if not vt['medias']:
            st.info('Hace falta más historia de precios para este análisis.')
        else:
            todos = vt['medias'] + vt['osc']
            etq, a, n, b = etiqueta_votos(todos)
            st.markdown(f'**Resumen técnico: {etq}** · {a} a favor · {n} neutrales · {b} en contra (de {len(todos)} indicadores)')
            for titulo, lista, expl in (('Tendencia (medias móviles)', vt['medias'], 'Una media móvil es el precio promedio de los últimos días. Si el precio está sobre ella, la tendencia acompaña; si está debajo, no.'), ('Fuerza del movimiento (osciladores)', vt['osc'], 'Miden qué tan rápido subió o bajó el precio: ayudan a ver si hay exceso en algún sentido.')):
                et, a2, n2, b2 = etiqueta_votos(lista)
                st.markdown(f'**{titulo}:** {et.lower()} ({a2} a favor, {n2} neutrales, {b2} en contra)')
                st.caption(expl)
                tabla = pd.DataFrame({'Indicador': [x[0] for x in lista], 'Señal': [{'compra': '🟢 Compra', 'venta': '🔴 Venta', 'neutral': '⚪ Neutral'}[x[1]] for x in lista], 'Qué dice': [x[2] for x in lista]})
                st.dataframe(tabla, hide_index=True, width='stretch')
            st.caption('Los indicadores técnicos miran solo el precio pasado. Sirven para elegir el momento, no para decidir si la empresa vale la pena.')
    with tabs[3]:
        if es_etf:
            st.info('Los ETF no presentan resultados como una empresa.')
        else:
            tr = _fila(d['trim'], ('Total Revenue', 'Operating Revenue'))
            gan = _fila(d['trim'], ('Net Income',))
            if tr is not None and (not tr.dropna().empty):
                tr = tr.dropna().sort_index()
                fig = go.Figure(go.Bar(x=[_mes(x) for x in tr.index], y=tr.values / 1000000000.0, name='Ventas', marker_color=INK))
                if gan is not None:
                    g2 = gan.reindex(tr.index)
                    fig.add_trace(go.Bar(x=[_mes(x) for x in tr.index], y=g2.values / 1000000000.0, name='Ganancia', marker_color=GAIN))
                fig.update_layout(height=300, barmode='group', margin=dict(l=0, r=0, t=10, b=0), plot_bgcolor='#fff', paper_bgcolor='rgba(0,0,0,0)', legend=dict(orientation='h', y=1.12))
                fig.update_yaxes(title_text='miles de millones de US$', gridcolor='#DCE1E8')
                st.markdown('**Ventas y ganancia por trimestre**')
                st.plotly_chart(fig, width='stretch', config={'displayModeBar': False}, key=f'{clave}_trim')
                if len(tr) >= 5:
                    st.caption(f'Último trimestre: ventas {_mm(tr.iloc[-1])}, {(tr.iloc[-1] / tr.iloc[-5] - 1) * 100:+.0f}% frente al mismo trimestre del año anterior. Ventas: lo que la empresa cobró. Ganancia: lo que le quedó después de todos los gastos e impuestos.')
            an = _fila(d['anual'], ('Total Revenue', 'Operating Revenue'))
            if an is not None and (not an.dropna().empty):
                an = an.dropna().sort_index()
                crec = [f'{x.year}: {_mm(v)}' + (f' ({(v / an.iloc[i - 1] - 1) * 100:+.0f}%)' if i else '') for i, (x, v) in enumerate(an.items())]
                st.markdown('**Ventas por año:** ' + ' · '.join(crec))
            mg = []
            for etq_, nom in ((('Gross Profit',), 'Margen bruto'), (('Operating Income',), 'Margen operativo'), (('Net Income',), 'Margen neto')):
                fl = _fila(d['trim'], etq_)
                if fl is not None and tr is not None and len(tr):
                    mg.append((nom, (fl.reindex(tr.index) / tr * 100).dropna()))
            if mg:
                fig = go.Figure()
                for (nom, serie), col in zip(mg, (INK, AMBER, GAIN)):
                    fig.add_trace(go.Scatter(x=[_mes(x) for x in serie.index], y=serie.values, name=nom, mode='lines+markers', line=dict(color=col, width=2)))
                fig.update_layout(height=260, margin=dict(l=0, r=0, t=10, b=0), plot_bgcolor='#fff', paper_bgcolor='rgba(0,0,0,0)', legend=dict(orientation='h', y=1.15))
                fig.update_yaxes(ticksuffix='%', gridcolor='#DCE1E8')
                st.markdown('**Cuánto le queda de cada dólar que vende (márgenes)**')
                st.plotly_chart(fig, width='stretch', config={'displayModeBar': False}, key=f'{clave}_mg')
                st.caption('Si los márgenes suben, la empresa gana más por cada venta. Si bajan, algo le está costando más (o tiene que bajar precios).')
            f = d['fechas']
            if f is not None and (not f.empty) and ('Reported EPS' in f.columns):
                rep = f.dropna(subset=['Reported EPS']).head(8)
                prox = f[f['Reported EPS'].isna()]
                if len(prox):
                    pf = prox.index[-1]
                    est = prox['EPS Estimate'].iloc[-1]
                    st.markdown(f'**Próximo resultado: {pf:%d-%m-%Y}**' + (f' · se espera una ganancia de US$ {est:.2f} por acción.' if pd.notna(est) else '.'))
                if len(rep):
                    sup = rep['Surprise(%)'].dropna()
                    st.markdown(f'**Últimos {len(rep)} resultados contra lo esperado:** superó en {int((sup > 0).sum())}, igualó en {int((sup == 0).sum())}, quedó abajo en {int((sup < 0).sum())}.')
                    tab = pd.DataFrame({'Fecha': [x.strftime('%d-%m-%Y') for x in rep.index], 'Esperado': rep['EPS Estimate'].values, 'Real': rep['Reported EPS'].values, 'Diferencia %': rep['Surprise(%)'].values})
                    st.dataframe(tab, hide_index=True, width='stretch', column_config={'Esperado': st.column_config.NumberColumn(format='$%.2f'), 'Real': st.column_config.NumberColumn(format='$%.2f'), 'Diferencia %': st.column_config.NumberColumn(format='%+.1f%%')})
                    st.caption('Los analistas estiman la ganancia por acción antes de cada reporte. «Superó» significa que la empresa ganó más de lo esperado. Aun así el precio puede bajar si lo que dice sobre el futuro decepciona.')
    with tabs[4]:
        if es_etf:
            st.info('Los ETF no tienen balance propio: su riesgo está en lo que contiene el fondo.')
        else:
            deuda, caja, ebitda, fcf = (info.get('totalDebt'), info.get('totalCash'), info.get('ebitda'), info.get('freeCashflow'))
            filas = []
            if info.get('sector') == 'Financial Services':
                st.info('Es una empresa financiera (banco, aseguradora o similar): su deuda y su caja son parte del negocio y no se leen como en otras empresas, así que no se evalúan acá. Para estas conviene mirar la rentabilidad sobre su patrimonio y el P/E.')
                deuda = caja = ebitda = None

            def luz(ok):
                return '🟢' if ok is True else '🔴' if ok is False else '⚪'
            filas.append((luz(None if deuda is None or caja is None else caja >= deuda), 'Caja contra deuda', f'caja {_mm(caja)} · deuda {_mm(deuda)}', 'Más caja que deuda es una posición muy cómoda.'))
            filas.append((luz(None if not deuda or not ebitda else deuda / ebitda <= 3), 'Años para pagar la deuda', f'{deuda / ebitda:.1f} años de ganancia operativa' if deuda and ebitda else ND, 'Hasta 3 años se considera manejable.'))
            filas.append((luz(None if fcf is None else fcf > 0), 'Caja libre', _mm(fcf), 'La plata que sobra después de gastos e inversiones. Positiva = no depende de pedir prestado.'))
            cr = info.get('currentRatio')
            filas.append((luz(None if cr is None else cr >= 1), 'Liquidez (corto plazo)', f'{cr:.2f}' if cr is not None else ND, 'Si es mayor a 1, tiene con qué pagar lo que vence en el año.'))
            roe = info.get('returnOnEquity')
            filas.append((luz(None if roe is None else roe >= 0.1), 'Rentabilidad sobre su patrimonio', f'{roe * 100:.0f}%' if roe is not None else ND, 'Qué tanto rinde el dinero de los accionistas. Más de 10% es sólido.'))
            st.markdown('**Salud financiera**')
            st.dataframe(pd.DataFrame({'': [x[0] for x in filas], 'Qué miramos': [x[1] for x in filas], 'Dato': [x[2] for x in filas], 'Cómo leerlo': [x[3] for x in filas]}), hide_index=True, width='stretch')
            pe, fpe, peg, ps = (info.get('trailingPE'), info.get('forwardPE'), info.get('pegRatio'), info.get('priceToSalesTrailing12Months'))
            st.markdown('**Valuación: ¿cuánto estás pagando?**')
            val = pd.DataFrame({'Medida': ['P/E (precio / ganancia de los últimos 12 meses)', 'P/E proyectado (precio / ganancia esperada)', 'PEG (P/E contra el crecimiento)', 'Precio / ventas'], 'Dato': [f'{pe:.1f}' if pe else ND, f'{fpe:.1f}' if fpe else ND, f'{peg:.2f}' if peg else ND, f'{ps:.1f}' if ps else ND], 'Cómo leerlo': ['Años de ganancia que pagás por la acción. Más bajo = más barata.', 'Lo mismo, usando la ganancia que esperan los analistas. Más bajo que el P/E actual = se espera que las ganancias crezcan.', 'Menos de 1 suele indicar que el crecimiento justifica el precio.', 'Cuánto pagás por cada dólar de ventas.']})
            st.dataframe(val, hide_index=True, width='stretch')
            if info.get('beta'):
                st.markdown(f"**Volatilidad (beta): {info['beta']:.2f}.** 1 se mueve igual que el mercado; más de 1 se mueve más (sube más y baja más).")
            st.caption('Los semáforos son una guía simple de lectura, no una recomendación. Un dato en gris (⚪) significa que la fuente no lo informa.')
