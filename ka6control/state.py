"""Estado que el panel ha puesto en la tarjeta.

ALSA no refleja el estado real de la escucha directa (NOTAS.md), así que el
panel recuerda lo que puso y lo vuelve a aplicar al abrirse y al reconectar.

    escucha_directa: qué parejas de salida reciben la escucha
    modo:            "hardware" (sin retardo, sin nivel) o "software" (PipeWire)
    nivel_software:  nivel de la escucha por software, en décimas de dB
    mute:            canales en mute, por lado ("in"/"out"), 6 valores
    nivel_mute:      nivel lineal al que vuelve cada canal al quitar el mute
    enlace:          parejas 1-2, 3-4 y 5-6 enlazadas en estéreo, por lado
    zoom:            tamaño de todo el panel (QT_SCALE_FACTOR), de ZOOM_MIN a ZOOM_MAX
    ventana:         tamaño de la ventana al cerrarla [ancho, alto], o None
"""

from __future__ import annotations

import json
import os
from pathlib import Path

ZOOM_MIN, ZOOM_MAX, ZOOM_DEFAULT = 0.6, 1.4, 0.85

PATH = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "ka6-control" / "estado.json"


def default() -> dict:
    return {"escucha_directa": {"1-2": False, "3-4": False},
            "modo": "hardware", "nivel_software": 0,
            "mute": {"in": [False] * 6, "out": [False] * 6},
            "nivel_mute": {"in": [1.0] * 6, "out": [1.0] * 6},
            "enlace": {"in": [True, True, False], "out": [True, True, False]},
            "zoom": ZOOM_DEFAULT, "ventana": None}


def load() -> dict:
    st = default()
    try:
        data = json.loads(PATH.read_text())
    except (OSError, json.JSONDecodeError):
        return st
    ed = data.get("escucha_directa", {})
    st["escucha_directa"] = {k: bool(ed.get(k, False)) for k in st["escucha_directa"]}
    if data.get("modo") in ("hardware", "software"):
        st["modo"] = data["modo"]
    for side in ("in", "out"):
        try:
            m = [bool(x) for x in data["mute"][side]][:6]
            lv = [max(0.0, min(1.0, float(x))) for x in data["nivel_mute"][side]][:6]
            if len(m) == 6 and len(lv) == 6:
                st["mute"][side], st["nivel_mute"][side] = m, lv
        except (KeyError, TypeError, ValueError):
            pass
        try:
            e = [bool(x) for x in data["enlace"][side]][:3]
            if len(e) == 3:
                st["enlace"][side] = e
        except (KeyError, TypeError, ValueError):
            pass
    try:
        st["nivel_software"] = max(-600, min(0, int(data.get("nivel_software", 0))))
    except (TypeError, ValueError):
        pass
    try:
        st["zoom"] = round(max(ZOOM_MIN, min(ZOOM_MAX, float(data.get("zoom", ZOOM_DEFAULT)))), 2)
    except (TypeError, ValueError):
        pass
    try:
        w, h = (int(x) for x in data["ventana"])
        if w >= 300 and h >= 200:
            st["ventana"] = [w, h]
    except (KeyError, TypeError, ValueError):
        pass
    return st


def save(state: dict) -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(PATH)
