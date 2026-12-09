"""Corte del subwoofer: el paso bajo de la salida "Subwoofer" de PipeWire.

El filtro vive en ~/.config/pipewire/pipewire.conf.d/50-komplete-sub.conf (fuera
del repo): cuatro bq_lowpass en serie de dos (LR4), lpL1/lpL2 y lpR1/lpR2. Se
cambia de dos maneras a la vez:

  - en caliente, con los parámetros del nodo `subwoofer` (sin reiniciar PipeWire,
    así que no corta Bitwig);
  - en el archivo, para que se mantenga al reiniciar. Solo se tocan los cuatro
    valores `"Freq" = N`; si no hay exactamente cuatro, no se escribe nada.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

CONF = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / \
    "pipewire" / "pipewire.conf.d" / "50-komplete-sub.conf"
NODE_NAME = "subwoofer"
FILTERS = ("lpL1", "lpL2", "lpR1", "lpR2")
MIN_HZ, MAX_HZ = 40, 160

_FREQ = re.compile(r'("Freq"\s*=\s*)([0-9]+(?:\.[0-9]+)?)')
_HEAD = re.compile(r"(paso bajo LR4 a )\d+( Hz)")


def _node() -> tuple[int, dict] | None:
    """(id, parámetros del filtro) del nodo subwoofer, o None si no está."""
    try:
        data = json.loads(subprocess.run(["pw-dump"], capture_output=True, text=True,
                                         timeout=4).stdout or "[]")
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        return None
    for obj in data:
        info = obj.get("info") or {}
        if (info.get("props") or {}).get("node.name") != NODE_NAME:
            continue
        for p in (info.get("params") or {}).get("Props", []):
            ps = p.get("params") or []
            if ps and str(ps[0]).startswith(FILTERS[0]):
                return obj["id"], {ps[i]: ps[i + 1] for i in range(0, len(ps) - 1, 2)}
    return None


def read_cutoff() -> tuple[int, float] | None:
    """(id del nodo, corte actual en Hz), o None si no hay filtro de sub."""
    found = _node()
    if not found:
        return None
    nid, params = found
    f = params.get(f"{FILTERS[0]}:Freq")
    return (nid, float(f)) if f is not None else None


def set_live(nid: int, hz: float) -> bool:
    hz = float(max(MIN_HZ, min(MAX_HZ, hz)))
    pairs = " ".join(f'"{f}:Freq" {hz:.1f}' for f in FILTERS)
    r = subprocess.run(["pw-cli", "set-param", str(nid), "Props", f"{{ params = [ {pairs} ] }}"],
                       capture_output=True, timeout=2)
    return r.returncode == 0


def save(hz: float) -> bool:
    """Escribe el corte en el archivo de configuración (sin reiniciar nada)."""
    try:
        text = CONF.read_text()
    except OSError:
        return False
    if len(_FREQ.findall(text)) != len(FILTERS):
        return False  # no es el archivo que esperamos: no tocar
    hz = int(round(max(MIN_HZ, min(MAX_HZ, hz))))
    new = _FREQ.sub(lambda m: f"{m[1]}{hz}.0", text)
    new = _HEAD.sub(lambda m: f"{m[1]}{hz}{m[2]}", new)
    if new == text:
        return True
    tmp = CONF.with_suffix(".conf.tmp")
    tmp.write_text(new)
    tmp.replace(CONF)
    return True
