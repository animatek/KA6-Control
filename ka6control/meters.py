"""Medidores de pico de las 6 entradas y las 6 salidas.

Cada lado es un `pw-record` en crudo (float32, 6 canales AUX0..AUX5):
  - entradas: el nodo pro-input de la tarjeta
  - salidas:  el monitor del nodo pro-output (stream.capture.sink)

Solo se LEE. Nunca se reproduce nada hacia la tarjeta desde aquí: leer el
monitor de una salida y mandarlo a esa misma salida cierra un bucle que dejó la
Komplete muda el 2026-12-09.
"""

from __future__ import annotations

import subprocess

import numpy as np
from PySide6.QtCore import QThread, Signal

CHANNELS = 6
RATE = 48000
BLOCK_FRAMES = 512  # ~10,7 ms a 48 kHz
CHANNEL_MAP = ",".join(f"AUX{i}" for i in range(CHANNELS))


class MeterReader(QThread):
    """Emite `levels` (lista de 6 picos lineales 0..1) por bloque."""

    levels = Signal(list)

    def __init__(self, node: str, monitor: bool, parent=None):
        super().__init__(parent)
        self.node = node
        self.monitor = monitor
        self._proc: subprocess.Popen | None = None
        self._stop = False

    def run(self) -> None:
        props = "stream.dont-remix=true node.passive=true node.dont-reconnect=true"
        if self.monitor:
            props += " stream.capture.sink=true"
        name = "ka6-control.salidas" if self.monitor else "ka6-control.entradas"
        cmd = ["pw-record", "-a", "--target", self.node,
               "--format", "f32", "--rate", str(RATE),
               "--channels", str(CHANNELS), "--channel-map", CHANNEL_MAP,
               "--latency", f"{BLOCK_FRAMES}",
               "-P", f"{{ {props} node.name={name} }}", "-"]
        try:
            self._proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                          stderr=subprocess.DEVNULL)
        except OSError:
            return
        nbytes = BLOCK_FRAMES * CHANNELS * 4
        assert self._proc.stdout is not None
        while not self._stop:
            data = self._proc.stdout.read(nbytes)
            if not data:
                break
            frames = len(data) // (CHANNELS * 4)
            if frames == 0:
                continue
            a = np.frombuffer(data[:frames * CHANNELS * 4], dtype=np.float32)
            peaks = np.abs(a.reshape(frames, CHANNELS)).max(axis=0)
            self.levels.emit(peaks.tolist())

    def stop(self) -> None:
        self._stop = True
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        self.wait(1500)
