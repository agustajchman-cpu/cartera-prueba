"""Solo para la web: pide la contraseña y trae la cartera del repositorio privado con una llave de solo lectura.

La app del escritorio no usa este archivo. Los secretos están en «Secrets» de Streamlit, sección [web]: `clave` y `llave`.
Sin esa sección muestra la cartera inventada. Si la sección está incompleta o no se pueden traer los datos, no muestra nada.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import streamlit as st

RAIZ = Path(__file__).resolve().parents[1]
DATOS, INVENTADOS = RAIZ / "data", RAIZ / "data_prueba"
REPO = "ssh://git@ssh.github.com:443/agustajchman-cpu/cartera-datos.git"
# Llave pública oficial de GitHub (api.github.com/meta): evita conectarse a un impostor
GITHUB = "[ssh.github.com]:443 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl\n"
PROPIOS = ("universo_sp500.csv", "respaldo_datos.json", "cache_precarga")   # de la web: no vienen en el envío
CADA_SEG = 300
FALLOS_MAX, FRENO_SEG = 8, 600
_lock = threading.Lock()
_e: dict = {"mirado": 0.0, "commit": "", "enviado": "", "error": "", "carpeta": None, "fallos": []}


def _secretos() -> dict | None:
    try:
        return dict(st.secrets["web"]) if "web" in st.secrets else None
    except Exception:  # noqa: BLE001  (no hay archivo de secretos)
        return None


def _git(sec: dict, *a: str) -> str:
    c = _e["carpeta"]
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    if sec.get("llave"):
        env["GIT_SSH_COMMAND"] = (f'ssh -F /dev/null -i "{c}/llave" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=15 '
                                  f'-o StrictHostKeyChecking=yes -o UserKnownHostsFile="{c}/github"')
    r = subprocess.run(["git", *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, env=env)
    if r.returncode:
        print("web_leer:", a[0] if a[0] != "-C" else a[2], r.stderr.strip()[-300:])   # queda en el registro, no en la pantalla
        raise RuntimeError("no pude conectar con el lugar donde está guardada la cartera")
    return r.stdout.strip()


def _copiar(origen: Path, archivos: list[str]) -> None:
    for n in archivos:
        d = DATOS / n
        d.parent.mkdir(parents=True, exist_ok=True)
        t = d.with_name(d.name + ".tmp")
        shutil.copyfile(origen / n, t)
        t.replace(d)
    for p in [x for x in DATOS.rglob("*") if x.is_file()]:   # lo que ya no viene, se va
        r = p.relative_to(DATOS)
        if r.as_posix() not in archivos and r.parts[0] not in PROPIOS:
            p.unlink(missing_ok=True)


def traer(sec: dict) -> dict:
    """Deja en data/ el último envío. Si falla, sigue con el último bueno; si nunca hubo uno, lo dice en `error`."""
    with _lock:
        if time.time() - _e["mirado"] < (CADA_SEG if _e["commit"] else 20):
            return _e
        _e["mirado"] = time.time()
        try:
            if _e["carpeta"] is None:
                c = Path(tempfile.mkdtemp(prefix="cartera-"))
                _e["carpeta"] = c.as_posix()
                (c / "github").write_text(GITHUB, encoding="ascii")
                (c / "llave").touch(mode=0o600)
                (c / "llave").write_text(str(sec.get("llave", "")).strip() + "\n", encoding="ascii", newline="\n")
            repo = Path(_e["carpeta"]) / "datos"
            if not (repo / ".git").exists():
                shutil.rmtree(repo, ignore_errors=True)
                _git(sec, "clone", "-q", "--depth", "1", "-c", "core.autocrlf=false", str(sec.get("repo") or REPO), repo.as_posix())
            else:
                _git(sec, "-C", repo.as_posix(), "fetch", "-q", "--depth", "1", "origin", "main")
                _git(sec, "-C", repo.as_posix(), "reset", "-q", "--hard", "FETCH_HEAD")
            commit = _git(sec, "-C", repo.as_posix(), "rev-parse", "HEAD")
            if commit != _e["commit"]:
                sello = json.loads((repo / "envio.json").read_text(encoding="utf-8"))
                for n, h in sello["archivos"].items():
                    if hashlib.sha256((repo / n).read_bytes()).hexdigest() != h:
                        raise RuntimeError("el último envío llegó incompleto")
                if "posiciones.csv" not in sello["archivos"]:
                    raise RuntimeError("el último envío llegó incompleto")
                _copiar(repo, list(sello["archivos"]))
                _e.update(commit=commit, enviado=sello["enviado"])
            _e["error"] = ""
        except subprocess.TimeoutExpired:
            _e["error"] = "la conexión tardó demasiado"
        except Exception as ex:  # noqa: BLE001
            _e["error"] = str(ex)[:120] if isinstance(ex, RuntimeError) else "no pude leer el último envío"
        return _e


def olvidar() -> None:
    """Botón «Actualizar precios»: también vuelve a mirar si hay cambios en la cartera."""
    with _lock:
        _e["mirado"] = min(_e["mirado"], time.time() - CADA_SEG + 20)


def _pedir_clave(clave: str) -> None:
    if st.session_state.get("web_ok") and hmac.compare_digest(st.session_state["web_ok"], hashlib.sha256(clave.encode()).hexdigest()):
        return
    st.markdown("## Mi cartera")
    with st.form("acceso"):
        pw = st.text_input("Contraseña", type="password", autocomplete="current-password")
        entrar = st.form_submit_button("Entrar")
    if entrar:
        ahora = time.time()
        with _lock:
            _e["fallos"] = [f for f in _e["fallos"] if ahora - f < FRENO_SEG]
            frenado = len(_e["fallos"]) >= FALLOS_MAX
        if frenado:
            st.error("Demasiados intentos. Probá de nuevo en 10 minutos.")
        elif hmac.compare_digest(pw.encode(), clave.encode()):
            st.session_state["web_ok"] = hashlib.sha256(clave.encode()).hexdigest()
            st.rerun()
        else:
            with _lock:
                _e["fallos"].append(ahora)
            time.sleep(1)
            st.error("Contraseña incorrecta.")
    st.stop()


def entrar() -> str:
    """Devuelve el cartel que va arriba. Si no corresponde mostrar la cartera, corta acá."""
    sec = _secretos()
    if sec is None:
        _copiar(INVENTADOS, [p.name for p in INVENTADOS.iterdir()])
        return f"Prueba: la cartera de esta página es inventada. Versión {(RAIZ / 'version.txt').read_text().strip()}."
    if len(str(sec.get("clave", ""))) < 10 or not (sec.get("llave") or sec.get("repo")):
        st.error("La web todavía no está configurada.")
        st.stop()
    _pedir_clave(str(sec["clave"]))
    e = traer(sec)
    if not e["commit"]:
        st.error(f"No puedo mostrar la cartera ahora: {e['error']}. Recargá la página en un minuto.")
        st.stop()
    f = dt.datetime.fromisoformat(e["enviado"])
    return (f"Cartera al {f:%d-%m-%Y} a las {f:%H:%M} (último cambio enviado). Los precios se buscan solos cada vez que abrís la página."
            + (f" Ahora no pude mirar si hay cambios nuevos: {e['error']}." if e["error"] else ""))
