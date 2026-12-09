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
| `External Clock (S/PDIF) Validity` | bool, solo lectura | Marca `on` **sin nada conectado al S/PDIF**: no parece fiable (ver abajo) |
| `Monitor Control Playback Switch` (numid=3) | 4 bool | Escucha directa, canales 1-4: **funciona por parejas** (ver abajo) |
| `Monitor Control Playback Switch`, índice 1 (numid=4) | 1 bool | Escucha directa, el «general»: actúa sobre **la última pareja tocada** |

## Escucha directa (probado de oído el 2026-12-09)

Topología USB: la Feature Unit 12 cuelga de las entradas físicas (terminal 1) y
entra, junto con lo que llega por USB (FU 10), en la Mixer Unit 13, que va a las
salidas. FU 12 solo tiene **Mute** en el canal 0 (master) y en los canales 1-4. Es
la escucha directa por hardware: entrada a salida sin pasar por el ordenador. En
ALSA el Mute sale invertido: `on` = suena, `off` = silenciado.

Prueba: sinte en las entradas 1-2 (-3 dB), monitores en las salidas 1-2, el
subwoofer en la 4 y nada en la 3 (después el sub pasó a las salidas 3-4). El ordenador no mandaba nada a ninguna salida
(medido), así que todo lo oído venía de la escucha directa.

| Paso | Qué se mandó (en orden) | Qué se oyó |
| --- | --- | --- |
| 1 | general `on` (todo lo demás `off`) | suena (no se precisó dónde) |
| 2 | general `off`; canales `on,on,on,on` | todo: monitores y sub |
| 3 | canales de `on,on,on,on` a `on,off,off,off` | **nada**, aunque el canal 1 sigue `on` |
| 4 | canales de `on,off,off,off` a `off,off,off,on` | solo el sub |
| 5 | canales `off` y luego solo `1.1 on` | monitores 1 y 2 (los dos) |
| 6 | de `1.1` a solo `1.2` (se manda 1 `off`, luego 2 `on`) | monitores 1 y 2 (los dos) |
| 7 | de `1.2` a solo `1.3` | solo el sub |
| 8 | canales `off` (lo último tocado: canal 3); general `on` | solo el sub |
| 9 | general `off`; canal 1 `on` y `off` (lo último tocado: pareja 1-2); general `on` | monitores, no el sub |

**Conclusión:**

- La tarjeta tiene **dos interruptores reales**: escucha directa en las salidas
  **1-2** y en las salidas **3-4**. Los canales 1 y 2 controlan la pareja 1-2, y
  los 3 y 4 la pareja 3-4.
- Dentro de una pareja **manda la última orden**: apagar el canal 2 apaga la
  pareja aunque el canal 1 siga marcado `on`. Eso explica el paso 3.
- El **general** (canal 0) no es un general: actúa sobre **la última pareja que
  se tocó**. El firmware parece guardar «pareja en curso» y aplicarle el master.
- **Lo que enseña ALSA no es el estado real.** snd-usb-audio solo manda al aparato
  los canales que cambian y guarda en caché lo último escrito, así que `amixer`
  puede decir `on` en una pareja que la tarjeta tiene apagada (paso 3).
- Las entradas 1-2 se oyeron en las dos parejas de salida. **Sin probar:** qué
  pasa con las entradas 3-4 (no había nada conectado).

**Para el panel:** dos interruptores, «Escucha directa en 1-2» y «en 3-4». Para
cambiar una pareja hay que escribir **los dos canales de esa pareja** con el mismo
valor (y el segundo debe llegar de verdad, aunque ALSA crea que no ha cambiado:
forzarlo escribiendo antes el contrario). No usar el general. El panel debe
recordar el estado que puso él, porque leer ALSA no es fiable.

Al acabar la prueba se dejó todo `off` (escucha directa apagada en las dos parejas).

**Hecho en el panel (2026-12-09):** dos botones, «Salidas 1-2» y «Salidas 3-4»,
que escriben así y recuerdan el estado. Probado de oído: cada pareja por separado,
las dos a la vez, y el estado recordado al cerrar y volver a abrir.

## S/PDIF (2026-12-09)

Sin nada conectado a la entrada S/PDIF, `External Clock (S/PDIF) Validity` dice
`on`. O no es fiable, o mide otra cosa. **Pendiente** de probar con un aparato con
salida S/PDIF coaxial (no hay ninguno a mano). No poner el reloj en S/PDIF sin
señal: se puede quedar sin audio.

## Preguntas abiertas

1. ~~¿Qué hacen los 5 interruptores «Monitor Control»?~~ Resuelto: escucha
   directa por parejas (arriba). Queda: ¿qué entradas llegan a cada pareja? Probar
   con algo en las entradas 3-4.
2. ¿La validez del S/PDIF es real? Probar con y sin cable (falta un aparato).
3. ¿Qué más ajusta el panel de NI? Plan: VM de Windows (`windows-nvme`) con el
   driver 5.22, la tarjeta pasada a la VM y Wireshark/usbmon grabando lo que
   manda al cambiar cada opción. Las capturas se guardan fuera de Git.
4. ¿Qué versión de firmware es la 0x0032 frente a los actualizadores 1.20 y 1.70?

## Volumen (2026-12-09)

La tarjeta **no tiene volumen por hardware**: en los descriptores, las Feature
Units 10 (USB a salidas) y 11 (entradas a USB) no traen ningún control, y la 12
solo los mutes de la escucha directa. El volumen es el de PipeWire: la propiedad
`channelVolumes` de los nodos pro-output y pro-input, lineal, un valor por canal
(AUX0-AUX5). Afecta a todo lo que pasa por la tarjeta, Bitwig (JACK) incluido.

- **WirePlumber ya lo guarda** entre sesiones (`~/.local/state/wireplumber/stream-properties`).
  El panel no guarda nada: lee y escribe en PipeWire, y se pone al día si se
  cambia desde KDE.
- `pw-cli set-param <id> Props '{ channelVolumes: [ ... ] }'` exige los 6 valores.
  El panel solo cambia los canales cuyo fader se ha movido y deja el valor exacto
  del resto (el fader va en pasos de 0,1 dB).
- **El volumen de entrada no cambia la escucha directa**: esa va por hardware, de
  la entrada a la salida. Solo cambia lo que recibe el ordenador (Bitwig, OBS…).
  Comprobado: la entrada 1 a 0,25 baja 12 dB lo que llega por PipeWire.
- **El volumen de entrada no evita la saturación**: se aplica después del
  conversor. Si un medidor de entrada llega a 0 dB, hay que bajar la ganancia en
  el mando de la tarjeta o el nivel del aparato.
- Los ids de nodo cambian si PipeWire se reinicia o la tarjeta se reconecta (pasó
  el 2026-12-09 a las 11:24: desconexión USB sin error previo en el kernel). El
  panel comprueba el nombre del nodo antes de leer o escribir.
- Los medidores de salida leen el monitor del nodo, que va **antes** del volumen
  (`monitorVolumes` a 1): enseñan lo que manda el ordenador, no lo que sale tras
  el fader.

## Escucha por software (2026-12-09)

La escucha directa por hardware no tiene nivel, así que el panel ofrece la
alternativa por PipeWire: un `pw-loopback` por pareja de salidas encendida,
de las entradas 1-2 (AUX0-AUX1) a AUX0-AUX1 o AUX2-AUX3, con nivel propio
(`channelVolumes` del nodo de salida del loopback).

- Lee la entrada, nunca el monitor de la salida: no se cierra el bucle del 09/12.
- Al pasar a software se apaga primero el hardware, y al volver a hardware se para
  primero el software: no se oye la entrada dos veces.
- Los procesos van en su propia sesión y sobreviven al panel. El panel los
  encuentra por `node.name` (`ka6.escucha-sw.12` y `.34`); **el pid está en el
  cliente** (`client.id` del nodo -> `application.process.id`), no en el nodo.
- Con `node.dont-reconnect`, si la tarjeta se desconecta se quedan sin destino:
  el panel los rearranca al reconectar, y cada 5 s vuelve a ponerlos si faltan.
- Pasan por el volumen de entrada de PipeWire (los faders de entrada sí les afectan).
- Retardo: el de un ciclo más de PipeWire (256 muestras = 5,3 ms) sobre el de ida y
  vuelta de la tarjeta; en total unos 10-15 ms.
- Probado sin ventana: cambio de modo, parejas, nivel (-12 dB = 0,251), reabrir el
  panel sin duplicar y parada al volver a hardware. 1 xrun en toda la prueba.

## Mute por canal (2026-12-09)

PipeWire solo tiene mute por nodo, no por canal. El botón M del panel pone el canal
a 0 en `channelVolumes` y guarda su nivel en `estado.json` (`nivel_mute`) para
devolverlo al quitar el mute. Con el mute puesto, el fader enseña y cambia el nivel
guardado. Si el canal sube desde fuera (KDE), el panel lo toma como mute quitado.
Probado sin ventana en la entrada 6.

## Mando MAIN (salidas 1-2)

No aparece en los controles USB y los medidores no se mueven al girarlo: se
supone **analógico**, después del conversor. Sin confirmar con eventos de la tarjeta.

## Enlace estéreo (2026-12-09)

Botón «Estéreo» debajo de cada pareja (1-2, 3-4, 5-6), en entradas y salidas:
con el enlace, cualquier fader mueve los dos y cualquier M silencia los dos. Al
enlazar, el derecho copia el nivel y el mute del izquierdo. Por defecto van
enlazadas la 1-2 y la 3-4; la 5-6 (S/PDIF) suelta. Se guarda en `estado.json`
(`enlace`). Si PipeWire tiene niveles distintos en una pareja enlazada (por
ejemplo, cambiados desde KDE), se ven tal cual hasta que se mueve un fader.
Probado sin ventana en las entradas 5-6.

## Subwoofer (fuera del repo)

Es un **JBL SUB200/230** activo: entradas de línea L/R (pasan por su filtro
interno, fijo, sin mando de corte), LFE (se salta el filtro) y bornes SPEAKER
LEVEL IN/OUT, que solo dejan pasar la señal de un amplificador externo: **no
amplifican satélites** (las NS-10 necesitan amplificador propio).

En `50-komplete-sub.conf`, el mismo 2026-12-09: estéreo por las salidas 3-4 con
corte a 120 Hz, luego a 80 Hz (retumbaba), después sin filtro (el sub ya filtra
en sus entradas L/R) y **de vuelta a 80 Hz**, que es como queda: sonaba mejor.
Medido con 80 Hz: 60 Hz llega al sub a -2,4 dB y 160 Hz a -24 dB respecto a 1-2. Si vuelve a retumbar, la otra opción es la entrada LFE
del sub con el filtro de PipeWire (ajustable) en mono por una salida.

## Corte del sub desde el panel (2026-12-09)

El filter-chain expone sus parámetros en caliente en el nodo `subwoofer`
(`Props` -> `params`: `lpL1:Freq`, `lpL2:Freq`, `lpR1:Freq`, `lpR2:Freq`), así que
el corte se cambia con `pw-cli set-param <id> Props '{ params = [ "lpL1:Freq" 70.0 ... ] }'`
sin reiniciar PipeWire. Medido con un tono de 160 Hz (componente de 160 Hz, no el
pico, porque sonaba música a la vez): 70 Hz -29,4 dB · 80 Hz -24,8 · 90 Hz -20,6 ·
120 Hz -12,4 · 160 Hz -6,0, que es lo esperado para un LR4.

El panel tiene un deslizador de 40 a 160 Hz en pasos de 5: cambia en caliente
mientras se mueve y, al soltar, guarda el valor en `50-komplete-sub.conf`.

## Faders de salida: dos fallos (2026-12-09)

1. **`pw-dump <id>` devuelve también los objetos que mencionan ese id** (los
   puertos del nodo), no siempre en el mismo orden. El panel cogía el primero:
   con el nodo de salida era un puerto, así que creía que el nodo no existía y
   desactivaba los faders. Ahora escoge el objeto cuyo id es exactamente ese.
2. **En las salidas pro-audio, PipeWire no pasa `channelVolumes` a `softVolumes`**,
   que es el volumen que se aplica de verdad; en las entradas sí (entrada 1 a 0,25:
   `softVolumes` 0,25 y -12 dB medidos). En las salidas, `channelVolumes` cambiaba
   y `softVolumes` seguía a 1,0, así que muy probablemente los faders de salida
   nunca bajaron el sonido (los medidores leen antes del volumen y no lo dejaban
   ver). Ahora el panel escribe los dos con el mismo valor (no se multiplican:
   comprobado en la entrada 1) y los iguala si algo cambia solo `channelVolumes`
   (KDE, WirePlumber al restaurar). **Confirmado de oído el 2026-12-09:** los
   faders de salida bajan los monitores.
   Nota: `params = [ "monitor.channel-volumes" true ]` hace que el monitor aplique
   `channelVolumes` por su cuenta: no sirve para medir lo que sale por el cable.

El fader de volumen del recuadro Subwoofer usa lo mismo sobre el nodo `subwoofer`; **confirmado de oído** el
2026-12-09: baja el sub.

## Nombres de los canales en Bitwig (2026-12-09)

En pro-audio los puertos se llaman `capture_AUX0..5` / `playback_AUX0..5`, y Bitwig
(por JACK de PipeWire) los enseña como «Pro capture_AUX0». PipeWire 1.6 admite
`node.channel-names` en los nodos: probado primero en un `pw-loopback` de prueba
(«playback_Monitor L») y luego puesto a la tarjeta con una regla de WirePlumber
(`53-ka6-nombres.conf`). Tras reiniciar WirePlumber, `jack_lsp` da
`Komplete Audio 6 Pro:playback_Monitor L`... y los enlaces del sub (AUX2-3 → Sub L/R),
de «Komplete + Sub» (AUX0-1 → Monitor L/R) y de los medidores siguen igual: van por
posición. «Pro» sale de `node.description` («Komplete Audio 6 Pro»); no se ha tocado.
Pendiente: verlo en Bitwig (un proyecto guardado con los nombres viejos tendrá que
volver a elegir entradas y salidas).

Nombres cambiados el mismo día, a petición: entradas 1-2 «System L/R», salidas 1-2
«Monitores L/R» y 3-4 «Subwoofer L/R» (en el panel, cabeceras «System», «Monitores»
y «Subwoofer»).
