# KA6-Control

Panel de control nativo para Linux de la **Native Instruments Komplete Audio 6
mk1** (USB `17cc:1001`). NI dejó de desarrollarla y nunca hizo panel para Linux.
Empezado el 2026-12-09. **Repo público:** `animatek/KA6-Control` (desde el
2026-12-09): nada de NI ni capturas USB, y nada que parezca oficial de NI.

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

Tamaño: el panel es **un bloque de 1510 × 920 que se escala entero con la ventana**
(`ScaledView`, un `QGraphicsView` con el panel dentro), como el de un plugin: sin
barras y sin recolocar nada; si la proporción no coincide, sobra fondo a los lados.
Abre al 85 % y recuerda el tamaño de la ventana. Como va dentro de una escena, la
hoja de estilos y la letra se ponen al bloque (`root`), no a la ventana. (Hubo antes
un zoom con Ctrl y una versión que recolocaba los recuadros: se quitaron por esto.)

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

Copias de ejemplo de las dos configuraciones en `ejemplos/` (sin el número de
serie de la tarjeta: `<SERIE>`). Si cambias la tuya, actualiza el ejemplo.

## Bandeja y una sola instancia

Cerrar la ventana la **esconde en la bandeja** (`QSystemTrayIcon`): el panel sigue
vigilando la tarjeta y reponiendo la escucha, pero para los medidores (`pw-record`)
hasta que se vuelve a mostrar. Clic en el icono: mostrar u ocultar; botón derecho:
«Salir». Solo hay un panel: `__main__.py` usa un `QLocalServer` («ka6-control») y una
segunda apertura le pide al primero que se muestre y se cierra. Sin bandeja (otro
escritorio), cerrar cierra como siempre.

**Autoarranque** (puesto el 2026-12-09): `~/.config/autostart/ka6-control.desktop`,
que lanza `ka6-control --bandeja` (arranca escondido; espera hasta 30 s a que
aparezca la bandeja al iniciar sesión). Lo pone y lo quita `instalar-lanzador.sh
--autoarranque` / `--sin-autoarranque`.

## Lanzador

`./instalar-lanzador.sh` pone `ka6-control.desktop` (con la ruta del repo) en
`~/.local/share/applications` y en el escritorio, y el icono `ka6control/icon.svg`
en `hicolor`. Si el repo cambia de sitio, volver a ejecutarlo. **Scripts nuevos:**
`/mnt/SPEED` es NTFS y el repo tiene `core.fileMode=false`, así que hay que marcarlos
con `git update-index --chmod=+x` antes del commit.

## Changelog

Al terminar un cambio relevante, se apunta en el changelog compartido con
`cambios apuntar "KA6-Control" "<qué cambió, verificación, commit>" -a <agente>`.
Nunca editando el archivo a mano (se rompe el enlace).
