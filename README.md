# KA6 Control

Panel de control para Linux de la **Native Instruments Komplete Audio 6 (mk1)**,
una tarjeta que NI dejó de desarrollar y para la que nunca hizo panel en Linux.

No es un driver: en Linux la tarjeta ya funciona con el driver de clase USB Audio
(`snd-usb-audio`) y PipeWire. Esto es el panel que faltaba.

## Qué hace

- **Medidores** de las 6 entradas y las 6 salidas, con pico y aviso de saturación.
- **Volumen por canal** (el de PipeWire), con **mute** en la cabecera de cada canal
  y **enlace estéreo** por parejas.
- **Escucha directa** de las entradas por hardware en las salidas 1-2 y 3-4, que el
  panel recuerda entre sesiones, o **por software** con nivel propio.
- **Reloj** (interno o S/PDIF), **frecuencia y latencia** reales de la tarjeta y de PipeWire.
- **Subwoofer** (opcional): corte del paso bajo y volumen de una salida «Subwoofer»
  hecha con un filtro de PipeWire.
- Aspecto oscuro inspirado en el mezclador de un DAW; la ventana se escala entera.
- Al cerrar la ventana se queda en la **bandeja del sistema** (clic para volver,
  botón derecho → Salir); abrirlo otra vez muestra el que ya estaba.

```bash
./ka6-control        # o: python3 -m ka6control
```

Requiere Python 3, PySide6, numpy, PipeWire (con `pw-record`, `pw-dump`, `pw-cli`)
y alsa-utils (`amixer`). Lo que se ha averiguado de la tarjeta está en [NOTAS.md](NOTAS.md).

Para tenerlo en el menú de aplicaciones y en el escritorio, con su icono:

```bash
./instalar-lanzador.sh                  # menú y escritorio
./instalar-lanzador.sh --autoarranque   # además, arranca solo al iniciar sesión, en la bandeja
./instalar-lanzador.sh --sin-autoarranque
```

`./ka6-control --bandeja` arranca el panel escondido en la bandeja.

## Configuración de audio de ejemplo

El panel funciona solo con la tarjeta en el perfil **Pro Audio**. Hay dos extras
opcionales en [`ejemplos/`](ejemplos); cada archivo explica dentro cómo se aplica y
cómo deshacerlo:

- **[`50-komplete-sub.conf`](ejemplos/50-komplete-sub.conf)** (PipeWire, va en
  `~/.config/pipewire/pipewire.conf.d/`): crea una salida **«Subwoofer»** con paso
  bajo (80 Hz de partida) hacia las salidas 3-4, y una salida **«Komplete + Sub»**
  que manda el sonido a la vez a los monitores (1-2) y al sub. Con ella el recuadro
  Subwoofer del panel cambia el corte y el volumen. Hay que poner el número de
  serie de tu tarjeta donde dice `<SERIE>`.
- **[`53-ka6-nombres.conf`](ejemplos/53-ka6-nombres.conf)** (WirePlumber, va en
  `~/.config/wireplumber/wireplumber.conf.d/`): da nombre a los canales que ven
  Bitwig y las demás aplicaciones («Monitores L», «Subwoofer L», «System L»…) en
  vez de `AUX0`-`AUX5`. Necesita PipeWire 1.6 o más nuevo.

## Licencia

**GPL-3.0-or-later** ([LICENSE](LICENSE)). El logo de Animatek (`ka6control/logo.svg`)
no entra en la licencia: es la marca del proyecto.

## Aviso

Proyecto independiente de [Animatek](https://animatek.net). No está hecho, apoyado
ni revisado por Native Instruments; «Komplete Audio 6» es una marca de su dueño y
aquí solo se usa para decir con qué tarjeta funciona. No incluye ni redistribuye
software ni firmware de Native Instruments.
