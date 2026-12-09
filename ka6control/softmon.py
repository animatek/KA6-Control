"""Escucha por software: las entradas 1-2 a una pareja de salidas, por PipeWire.

La alternativa a la escucha directa por hardware, que no tiene nivel (NOTAS.md).
Cada pareja encendida es un `pw-loopback` propio:

    entrada AUX0-AUX1  ->  pw-loopback  ->  salida AUX0-AUX1 (o AUX2-AUX3)

Lee la ENTRADA de la tarjeta, nunca el monitor de la salida: leer el monitor de
una salida y mandarlo a esa misma salida cierra el bucle que dejó la Komplete muda
el 2026-12-09.

Los procesos se lanzan en su propia sesión para que sigan vivos al cerrar el
panel (como la escucha directa, que sigue encendida en la tarjeta). El panel los
encuentra por su node.name y los ajusta a lo que tiene guardado.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from pathlib import Path

NODE = {"1-2": "ka6.escucha-sw.12", "3-4": "ka6.escucha-sw.34"}
OUT_POS = {"1-2": "AUX0 AUX1", "3-4": "AUX2 AUX3"}


def running() -> dict[str, tuple[int, int | None]]:
    """Pareja -> (id del nodo de salida del loopback, pid del proceso)."""
    try:
        data = json.loads(subprocess.run(["pw-dump"], capture_output=True, text=True,
                                         timeout=4).stdout or "[]")
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        return {}
    # el pid no está en el nodo sino en su cliente (client.id)
    pids = {}
    for obj in data:
        if str(obj.get("type", "")).endswith(":Client"):
            pid = ((obj.get("info") or {}).get("props") or {}).get("application.process.id")
            if pid:
                pids[obj["id"]] = int(pid)
    res = {}
    for obj in data:
        props = (obj.get("info") or {}).get("props") or {}
        for pair, name in NODE.items():
            if props.get("node.name") == name:
                res[pair] = (obj["id"], pids.get(props.get("client.id")))
    return res


def start(pair: str, source: str, sink: str) -> bool:
    name = NODE[pair]
    cmd = ["pw-loopback", "-n", name, "-c", "2", "-m", "[ AUX0 AUX1 ]",
           "-C", source, "-P", sink,
           "-i", f"{{ audio.position=[ AUX0 AUX1 ] stream.dont-remix=true "
                 f"node.dont-reconnect=true node.passive=true node.name={name}.entrada }}",
           "-o", f"{{ audio.position=[ {OUT_POS[pair]} ] stream.dont-remix=true "
                 f"node.dont-reconnect=true node.name={name} "
                 f"media.name=\"Escucha por software {pair}\" }}"]
    try:
        subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return False
    return True


def _is_ours(pid: int, pair: str) -> bool:
    try:
        cmd = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
    except OSError:
        return False
    return bool(cmd) and cmd[0].endswith(b"pw-loopback") and NODE[pair].encode() in cmd


def stop(pair: str, found: dict | None = None) -> None:
    found = running() if found is None else found
    if pair not in found:
        return
    _, pid = found[pair]
    if pid and _is_ours(pid, pair):
        os.kill(pid, signal.SIGTERM)


def wait_for(pair: str, timeout: float = 2.0) -> int | None:
    """Espera a que aparezca el nodo de una pareja recién lanzada."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = running()
        if pair in found:
            return found[pair][0]
        time.sleep(0.1)
    return None


def set_level(node_id: int, linear: float) -> bool:
    v = f"{max(0.0, min(1.0, linear)):.6f}"
    r = subprocess.run(["pw-cli", "set-param", str(node_id), "Props",
                        f"{{ channelVolumes: [ {v}, {v} ] }}"],
                       capture_output=True, timeout=2)
    return r.returncode == 0
