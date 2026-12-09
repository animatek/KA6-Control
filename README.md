# KA6 Control

Panel de control para Linux de la Native Instruments Komplete Audio 6 (mk1).

Prototipo: reloj (interno o S/PDIF), frecuencia y latencia reales, medidores de las
6 entradas y las 6 salidas, y la escucha directa por hardware en las salidas 1-2 y
3-4, que el panel recuerda entre sesiones. Cada entrada y cada salida tiene su
fader de volumen (el de PipeWire, por canal) y su mute. La escucha de las
entradas 1-2 puede ir por hardware (sin retardo ni nivel) o por software (con nivel).

```bash
./ka6-control
```

Requiere Python 3, PySide6, numpy, PipeWire y alsa-utils.
