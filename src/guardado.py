from __future__ import annotations
import datetime as dt
import hashlib
import pickle
import threading
import time
from pathlib import Path
from zoneinfo import ZoneInfo
CARPETA = Path(__file__).resolve().parents[1] / 'data' / 'cache_precarga'
NY = ZoneInfo('America/New_York')
_mem: dict = {}
_lock = threading.Lock()
_tipos: dict[str, str] = {}

def _abierta(ny: dt.datetime) -> bool:
    import semana as sm
    d = sm.dia(ny.date())
    if d['estado'] not in ('abre', 'media'):
        return False
    h, m = (int(x) for x in (d['cierre'] or '16:00').split(':'))
    return dt.time(9, 30) <= ny.time() < (dt.datetime.combine(ny.date(), dt.time(h, m)) + dt.timedelta(minutes=20)).time()

def _ultima_rueda(ny: dt.datetime) -> dt.date:
    import semana as sm
    d = ny.date() if ny.time() >= dt.time(9, 30) else ny.date() - dt.timedelta(days=1)
    for _ in range(10):
        if sm.dia(d)['estado'] in ('abre', 'media'):
            return d
        d -= dt.timedelta(days=1)
    return d

def tanda(tipo: str, ahora: dt.datetime | None=None) -> str:
    ny = ahora or dt.datetime.now(NY).replace(tzinfo=None)
    rueda = _ultima_rueda(ny).isoformat()
    if tipo == 'dia' or not _abierta(ny):
        return rueda
    if tipo == 'hora':
        return f'{rueda}-{ny.hour:02d}'
    return f'{rueda}-{ny.hour:02d}{ny.minute // 15}'

def _vacio(v) -> bool:
    if v is None:
        return True
    if hasattr(v, 'empty'):
        return bool(v.empty)
    if isinstance(v, dict):
        return not v or 'error' in v
    return False

def en_disco(tipo: str, bueno=None):

    def deco(fn):
        nombre = f'{fn.__module__}.{fn.__name__}'
        _tipos[fn.__name__] = tipo

        def envoltura(*args):
            tn = tanda(tipo)
            clave = (nombre, args)
            with _lock:
                m = _mem.get(clave)
            if m and m[0] == tn:
                return m[1]
            ruta = CARPETA / f"{fn.__name__}-{hashlib.sha1(repr(args).encode()).hexdigest()[:16]}-{tn.replace(':', '')}.pkl"
            if ruta.exists():
                try:
                    v = pickle.loads(ruta.read_bytes())
                    with _lock:
                        _mem[clave] = (tn, v)
                    return v
                except Exception:
                    pass
            v = fn(*args)
            if not (_vacio(v) if bueno is None else not bueno(v)):
                with _lock:
                    _mem[clave] = (tn, v)
                try:
                    CARPETA.mkdir(parents=True, exist_ok=True)
                    tmp = ruta.with_suffix('.tmp')
                    tmp.write_bytes(pickle.dumps(v))
                    tmp.replace(ruta)
                except Exception:
                    pass
            return v
        envoltura.__name__, envoltura.__doc__ = (fn.__name__, fn.__doc__)
        envoltura.sin_guardado = fn
        return envoltura
    return deco

def olvidar_precios() -> None:
    nombres = {n for n, t in _tipos.items() if t in ('precio', 'hora')}
    with _lock:
        for k in [k for k in _mem if k[0].rsplit('.', 1)[-1] in nombres]:
            del _mem[k]
    if CARPETA.exists():
        for p in CARPETA.glob('*.pkl'):
            if p.name.split('-', 1)[0] in nombres and (tanda('precio') in p.name or tanda('hora') in p.name):
                try:
                    p.unlink()
                except OSError:
                    pass

def limpiar(dias: int=4) -> int:
    if not CARPETA.exists():
        return 0
    limite, n = (time.time() - dias * 86400, 0)
    for p in CARPETA.glob('*.pkl'):
        try:
            if p.stat().st_mtime < limite:
                p.unlink()
                n += 1
        except OSError:
            pass
    return n

def precargar(tareas, pausa: float=0.4, cada_min: float=5, log=print) -> None:
    limpiar()
    while True:
        t0, pedidos = (time.time(), 0)
        for t in tareas():
            antes = time.time()
            try:
                t()
            except Exception:
                pass
            if time.time() - antes > 0.05:
                pedidos += 1
                time.sleep(pausa)
        if pedidos:
            log(f'[precarga {dt.datetime.now():%H:%M}] {pedidos} datos nuevos en {time.time() - t0:.0f} s')
        time.sleep(cada_min * 60)
