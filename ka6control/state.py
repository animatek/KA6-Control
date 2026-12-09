"""Estado que el panel ha puesto en la tarjeta.

ALSA no refleja el estado real de la escucha directa (NOTAS.md), así que el
panel recuerda lo que puso y lo vuelve a aplicar al abrirse y al reconectar.

    escucha_directa: qué parejas de salida reciben la escucha
    modo:            "hardware" (sin retardo, sin nivel) o "software" (PipeWire)
    nivel_software:  nivel de la escucha por software, en décimas de dB
"""

from __future__ import annotations

import json
import os
from pathlib import Path

PATH = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "ka6-control" / "estado.json"


def default() -> dict:
    return {"escucha_directa": {"1-2": False, "3-4": False},
            "modo": "hardware", "nivel_software": 0}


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
    try:
        st["nivel_software"] = max(-600, min(0, int(data.get("nivel_software", 0))))
    except (TypeError, ValueError):
        pass
    return st


def save(state: dict) -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(PATH)
