# Notas de la Komplete Audio 6 mk1

## Identificación (2026-12-09)

- USB `17cc:1001`, USB 2.0 (480 Mbit/s), `bcdDevice` 0x0032.
- USB Audio Class 2.0. Interfaces: control de audio, 2 de streaming (salida y
  entrada), MIDI streaming y una **Application Specific** (subclase DFU), que es
  por donde actualiza el firmware.
- En ALSA: tarjeta `K6`. Streams de 6 canales S32_LE (24 bits útiles),
  44,1 / 48 / 88,2 / 96 kHz. Salida asíncrona con endpoint de feedback.
- En PipeWire, con el perfil pro-audio: los canales son AUX0-AUX5.

## Controles UAC2 que expone (`amixer -c K6 contents`)

| Control | Tipo | Qué es |
| --- | --- | --- |
| `Audio Output Terminal Clock Source` | enum | Interno / S/PDIF |
| `Internal Clock Validity` | bool, solo lectura | |
| `External Clock (S/PDIF) Validity` | bool, solo lectura | Marca `on` **sin nada conectado al S/PDIF**: comprobar si es fiable |
| `Monitor Control Playback Switch` | 4 bool | **Por confirmar** |
| `Monitor Control Playback Switch`, índice 1 | 1 bool | **Por confirmar** |

## Preguntas abiertas

1. ¿Qué hacen los 5 interruptores «Monitor Control»? Probar uno a uno con
   `amixer -c K6 cset numid=3 on,off,off,off` escuchando con la escucha directa.
2. ¿La validez del S/PDIF es real? Probar con y sin cable.
3. ¿Qué más ajusta el panel de NI? Plan: VM de Windows (`windows-nvme`) con el
   driver 5.22, la tarjeta pasada a la VM y Wireshark/usbmon grabando lo que
   manda al cambiar cada opción. Las capturas se guardan fuera de Git.
4. ¿Qué versión de firmware es la 0x0032 frente a los actualizadores 1.20 y 1.70?
