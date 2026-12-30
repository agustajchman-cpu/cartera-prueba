from __future__ import annotations
import json
from pathlib import Path
import pandas as pd
import streamlit as st
import datos as dm
import guardado as gd
import oportunidades as op
AQUI = Path(__file__).parent
INTERVALOS = {'1m': ('1m', '7d', '1D', None), '2m': ('2m', '60d', '5D', None), '3m': ('1m', '7d', '1D', '3min'), '5m': ('5m', '60d', '5D', None), '15m': ('15m', '60d', '5D', None), '30m': ('30m', '60d', '1M', None), '1h': ('1h', '730d', '1M', None), '4h': ('1h', '730d', '3M', '4h'), 'D': ('1d', 'max', '1A', None), 'S': ('1wk', 'max', '5A', None), 'M': ('1mo', 'max', 'Todo', None)}
INTRADIA = ('1m', '2m', '3m', '5m', '15m', '30m', '1h', '4h')
HISTORIA = {'1m': '7 días', '2m': '60 días', '3m': '7 días', '5m': '60 días', '15m': '60 días', '30m': '60 días', '1h': '2 años', '4h': '2 años'}
ALTO = 640

@gd.en_disco('precio')
def datos_grafico(ticker: str, intervalo: str) -> pd.DataFrame:
    iv, per, _, agrupar = INTERVALOS[intervalo]
    h = dm.serie_i(ticker, per, iv)
    if agrupar and (not h.empty):
        kw = {'offset': '90min'} if agrupar == '4h' else {}
        h = h.resample(agrupar, **kw).agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last', 'Volume': 'sum'}).dropna(subset=['Close'])
    return calcular(h)

def calcular(h: pd.DataFrame) -> pd.DataFrame:
    h = h.dropna(subset=['Close']).copy()
    if h.empty:
        return h
    c = h['Close']
    for n in (20, 50, 200):
        h[f'sma{n}'] = c.rolling(n).mean()
    for n in (9, 21):
        h[f'ema{n}'] = c.ewm(span=n, adjust=False).mean()
    sd = c.rolling(20).std()
    h['bb_alta'], h['bb_baja'] = (h['sma20'] + 2 * sd, h['sma20'] - 2 * sd)
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    h['rsi'] = (100 - 100 / (1 + up / dn)).where(dn != 0, 100.0)
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    h['macd'], h['macd_sen'] = (macd, macd.ewm(span=9, adjust=False).mean())
    h['macd_hist'] = h['macd'] - h['macd_sen']
    return h

def niveles(v: pd.DataFrame, px: float, k: int=3) -> tuple[list[float], list[float]]:
    w = 5 if len(v) > 60 else 3
    altos, bajos = op.pivotes(v, w)
    cand = sorted([p for _, p in altos] + [p for _, p in bajos])
    grupos: list[list[float]] = []
    for p in cand:
        if grupos and p <= grupos[-1][-1] * 1.015:
            grupos[-1].append(p)
        else:
            grupos.append([p])
    ns = [sum(g) / len(g) for g in grupos]
    return (sorted([x for x in ns if x < px], reverse=True)[:k], sorted([x for x in ns if x >= px])[:k])

def _tiempos(idx: pd.DatetimeIndex, intradia: bool) -> list:
    if intradia:
        local = idx.tz_convert('America/New_York').tz_localize(None) if idx.tz is not None else idx
        return [int(t.timestamp()) for t in local.tz_localize('UTC')]
    return [t.strftime('%Y-%m-%d') for t in idx]

def carga(v: pd.DataFrame, ticker: str, etiqueta: str, compra: float | None) -> dict:
    intradia = etiqueta in INTRADIA
    v = v[~v.index.duplicated(keep='last')]
    ts = _tiempos(v.index, intradia)

    def linea(col: str) -> list[dict]:
        return [{'time': t, 'value': round(float(x), 4)} for t, x in zip(ts, v[col]) if pd.notna(x)]
    velas = [{'time': t, 'open': round(float(o), 4), 'high': round(float(h_), 4), 'low': round(float(lo), 4), 'close': round(float(c), 4)} for t, o, h_, lo, c in zip(ts, v['Open'], v['High'], v['Low'], v['Close'])]
    vol = [{'time': t, 'value': float(x), 'color': 'rgba(15,139,109,0.45)' if c >= o else 'rgba(214,69,80,0.45)'} for t, x, c, o in zip(ts, v['Volume'].fillna(0), v['Close'], v['Open'])]
    hist = [{'time': t, 'value': round(float(x), 4), 'color': 'rgba(15,139,109,0.55)' if x >= 0 else 'rgba(214,69,80,0.55)'} for t, x in zip(ts, v['macd_hist']) if pd.notna(x)]
    pisos, techos = niveles(v.tail(300), float(v['Close'].iloc[-1])) if len(v) > 12 else ([], [])
    return {'ticker': ticker, 'etiqueta': etiqueta, 'intradia': intradia, 'rango': INTERVALOS[etiqueta][2], 'compra': compra, 'velas': velas, 'vol': vol, 'sma20': linea('sma20'), 'sma50': linea('sma50'), 'sma200': linea('sma200'), 'ema9': linea('ema9'), 'ema21': linea('ema21'), 'bb_alta': linea('bb_alta'), 'bb_baja': linea('bb_baja'), 'rsi': linea('rsi'), 'macd': linea('macd'), 'macd_sen': linea('macd_sen'), 'macd_hist': hist, 'niveles': [{'p': round(p, 2), 'tipo': 'piso'} for p in pisos] + [{'p': round(p, 2), 'tipo': 'techo'} for p in techos]}

def html(datos: dict) -> str:
    plantilla = (AQUI / 'visor.html').read_text(encoding='utf-8').replace('__ALTO__', str(ALTO))
    lib = (AQUI / 'vendor' / 'lw.js').read_text(encoding='utf-8')
    cuerpo = json.dumps(datos, separators=(',', ':')).replace('</', '<\\/')
    return plantilla.replace('/*LW*/', lib).replace('/*DATA*/', cuerpo)
AYUDA = ['**Media 20 / 50 / 200:** el precio promedio de los últimos 20, 50 o 200 períodos. Sirven de piso o techo y muestran la tendencia.', '**EMA 9 / 21:** promedio que pesa más lo reciente; reacciona más rápido que la media común.', '**Bollinger:** un canal alrededor de la media de 20. Tocar el borde indica un movimiento fuerte, no una orden de comprar o vender.', '**Pisos y techos:** niveles donde el precio frenó antes (calculados con máximos y mínimos pasados). Verde = piso, rojo = techo.', '**RSI:** qué tan rápido subió o bajó el precio, de 0 a 100. Más de 70, subió mucho; menos de 30, bajó mucho.', '**MACD:** compara dos promedios para ver si la fuerza de la tendencia sube o baja. Cuando la línea azul cruza hacia arriba la naranja, suele marcar más fuerza compradora.', '**Fibonacci (herramienta de dibujo):** marcás de un extremo al otro de un tramo y aparecen los niveles de retroceso (38,2%, 50%, 61,8%), donde muchos operadores esperan un freno.']
LEYENDA = 'D = día · S = semana · M = mes'

def panel(ticker: str, clave: str, compra: float | None=None) -> None:
    etiqueta = st.segmented_control('Tamaño de cada vela', list(INTERVALOS), default='D', key=f'{clave}_vela', selection_mode='single', help='Cada vela resume un tiempo: con «D» cada vela es un día (apertura, máximo, mínimo y cierre); con «5m», cinco minutos. ' + LEYENDA) or 'D'
    h = datos_grafico(ticker, etiqueta)
    if h.empty or len(h) < 5:
        st.warning(f'No hay datos de {ticker} para velas de {etiqueta}. Probá con otro tamaño.')
        return
    if etiqueta in INTRADIA:
        st.caption(f'Con velas de {etiqueta} Yahoo entrega hasta {HISTORIA[etiqueta]} de historia.')
    else:
        st.caption(LEYENDA)
    st.iframe(html(carga(h, ticker, etiqueta, compra)), height=ALTO + 150)
    with st.expander('Qué significa cada herramienta'):
        for t_ in AYUDA:
            st.markdown(f'- {t_}')
        st.caption('Son herramientas de lectura del precio, no recomendaciones.')
