"""Estado que el panel ha puesto en la tarjeta.

ALSA no refleja el estado real de la escucha directa (NOTAS.md), así que el
panel recuerda lo que puso y lo vuelve a aplicar al abrirse y al reconectar.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

PATH = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "ka6-control" / "estado.json"

DEFAULT = {"escucha_directa": {"1-2": False, "3-4": False}}


def load() -> dict:
    try:
        data = json.loads(PATH.read_text())
    except (OSError, json.JSONDecodeError):
        return json.loads(json.dumps(DEFAULT))
    ed = data.get("escucha_directa", {})
    return {"escucha_directa": {k: bool(ed.get(k, False)) for k in DEFAULT["escucha_directa"]}}


def save(state: dict) -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(PATH)
