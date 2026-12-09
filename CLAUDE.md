# KA6-Control

Panel de control nativo para Linux de la **Native Instruments Komplete Audio 6
mk1** (USB `17cc:1001`). NI dejó de desarrollarla y nunca hizo panel para Linux.
Empezado el 2026-12-09.

## Lo que hay que saber antes de tocar nada

- **En Linux la tarjeta no necesita driver.** Es USB Audio Class 2.0 estándar:
  `snd-usb-audio` ya da las 6 salidas, las 6 entradas, 44,1-96 kHz y el MIDI. Este
  proyecto es el **panel**, no un driver.
- **No se hace driver de Windows.** Windows 10/11 ya la reconoce con su driver de
  clase; lo único que falta es ASIO, y lo dan el driver de NI 5.22 o FlexASIO. Un
  driver propio exigiría firma de Microsoft con certificado EV. Si algún día hay
  versión de Windows, será **el mismo panel**, no un driver.
- **`terceros/` no entra en Git**, ni se redistribuye nada de NI: instaladores,
  firmwares, ni capturas USB que los contengan. Se estudian, no se copian.
- **Nunca reproducir hacia la tarjeta lo que se lee de su monitor.** Leer el monitor
  del nodo de salida y mandarlo a ese mismo nodo cierra un bucle: el 2026-12-09
  dejó la Komplete muda con más de 6.000 xruns. Los medidores solo leen.
- **Nada de DFU (actualizar firmware) sin un plan escrito y aprobado.** La tarjeta
  tiene interfaz DFU; un fallo ahí la puede dejar inservible.
- **Antes de escribir un control nuevo, se prueba en el aparato y se apunta en
  `NOTAS.md` qué hace.** En la tarjeta, el panel solo escribe la escucha directa;
  el volumen de cada canal es el de PipeWire (`channelVolumes`), que ya guarda WirePlumber.
- **La escucha directa no se lee de ALSA**: su caché no es el estado real. El panel
  guarda lo que puso en `~/.config/ka6-control/estado.json` y lo vuelve a aplicar
  al abrirse y al reconectar la tarjeta. Cada cambio escribe los dos canales de
  la pareja (primero al contrario, luego al deseado); el «general» no se usa.

## Cómo se arranca

```bash
./ka6-control          # o: python3 -m ka6control
```

Tamaño: **Ctrl − / Ctrl + / Ctrl 0** cambian el zoom (85 % de partida, del 60 al
140 %). Es `QT_SCALE_FACTOR`, que solo se lee al arrancar: el panel guarda el zoom,
se cierra limpio (para los medidores) y se vuelve a abrir solo. La ventana se puede
hacer tan pequeña como se quiera y recuerda su tamaño: `reflow()` recoloca los
recuadros según el ancho (3 arriba, luego 2, luego 1 por fila; los mezcladores, 2 o 1)
y desplaza en vertical. Los textos solo se parten cuando un recuadro ya está solo en
su fila.

Python 3 + PySide6 + numpy (ya instalados en el sistema). Necesita `amixer`,
`pw-record`, `pw-metadata` y `pw-dump`.

## Estructura

- `ka6control/device.py`: lee la tarjeta (sysfs, `/proc/asound`, `amixer`, PipeWire).
- `ka6control/meters.py`: medidores con `pw-record` en crudo (6 canales AUX0-AUX5).
- `ka6control/ui.py`: la ventana (Qt). Letra grande y el aspecto del tema Animatek
  de Bitwig (colores sacados de `Bitwig-Mods/themes/animatek/generar.py`): canales
  como el mezclador de Bitwig, con cabecera de color por pareja y fader de caja.
- `ka6control/state.py`: el estado que el panel recuerda (escucha, modo y nivel).
- `ka6control/softmon.py`: la escucha por software (`pw-loopback` por pareja).
- `ka6control/subwoofer.py`: el corte del sub (en caliente y en `50-komplete-sub.conf`).
- `NOTAS.md`: lo que se sabe de la tarjeta: hallazgos, preguntas abiertas.
- `terceros/ni-instaladores/`: drivers, actualizadores y paneles de NI (Mac y PC).

## Config de audio relacionada (fuera del repo)

`~/.config/pipewire/pipewire.conf.d/50-komplete-sub.conf`: la salida
"Komplete + Sub" y la salida "Subwoofer" del JBL SUB200/230, en estéreo por las
salidas 3-4 con paso bajo (80 Hz de partida, además del filtro interno del sub).
El panel cambia ese corte en caliente y lo reescribe en el archivo: solo los cuatro
`"Freq" = N`, y nada si el archivo no tiene exactamente cuatro. Si se cambia la
forma del filtro a mano, mantener los nombres `lpL1`, `lpL2`, `lpR1` y `lpR2`. 

`~/.config/wireplumber/wireplumber.conf.d/53-ka6-nombres.conf`: los nombres de
los canales que ven Bitwig y las demás apps (`node.channel-names`): «System L/R» (entradas
1-2), «Monitores L/R», «Subwoofer L/R», «Salida 5/6» y «Entrada 3-6» en vez de `AUX0-AUX5`. El enrutado va por
posición (AUX), así que no depende de estos nombres; nada debe enlazar por nombre
de puerto. Si cambia lo que hay conectado, se cambian aquí y en `IN_NAMES`/`OUT_NAMES` de `ui.py`.

## Changelog

Al terminar un cambio relevante, se apunta en el changelog compartido con
`cambios apuntar "KA6-Control" "<qué cambió, verificación, commit>" -a <agente>`.
Nunca editando el archivo a mano (se rompe el enlace).
