"""Lectura del estado de la Komplete Audio 6 (mk1, USB 17cc:1001).

Todo sale de interfaces estándar de Linux, sin protocolo propio de NI:
  - /sys/bus/usb/devices     -> identificación y bcdDevice
  - /proc/asound/<id>/...    -> frecuencia real, periodo y estado del stream
  - amixer -c <id> contents  -> controles UAC2 (reloj, monitor)
  - pw-metadata / pw-dump    -> reloj del grafo de PipeWire y nombres de nodo

Solo lee: este módulo no cambia nada en la tarjeta.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

VENDOR_ID = "17cc"
PRODUCT_ID = "1001"  # Komplete Audio 6 mk1 (la mk2 es otro aparato)
CARD_NAME = "Komplete Audio 6"


def _run(cmd: list[str], timeout: float = 2.0) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True,
                              timeout=timeout).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


# --- USB -------------------------------------------------------------------

@dataclass
class UsbInfo:
    path: str
    product: str
    bcd_device: str
    speed_mbps: str
    serial: str


def find_usb() -> UsbInfo | None:
    for d in Path("/sys/bus/usb/devices").iterdir():
        try:
            if ((d / "idVendor").read_text().strip() == VENDOR_ID and
                    (d / "idProduct").read_text().strip() == PRODUCT_ID):
                rd = lambda n: (d / n).read_text().strip() if (d / n).exists() else ""
                return UsbInfo(d.name, rd("product"), rd("bcdDevice"),
                               rd("speed"), rd("serial"))
        except OSError:
            continue
    return None


# --- ALSA ------------------------------------------------------------------

def find_card_id() -> str | None:
    """Id corto de la tarjeta en ALSA (en esta máquina, 'K6')."""
    for card in Path("/proc/asound").glob("card[0-9]*"):
        try:
            if (card / "usbid").read_text().strip() == f"{VENDOR_ID}:{PRODUCT_ID}":
                return (card / "id").read_text().strip()
        except OSError:
            continue
    return None


@dataclass
class Control:
    numid: int
    name: str
    index: int
    type: str
    items: list[str]
    values: list[str]


def read_controls(card_id: str) -> dict[tuple[str, int], Control]:
    """Parsea `amixer contents`. Clave: (nombre, índice)."""
    out = _run(["amixer", "-c", card_id, "contents"])
    controls: dict[tuple[str, int], Control] = {}
    cur: Control | None = None
    for line in out.splitlines():
        if line.startswith("numid="):
            m = re.match(r"numid=(\d+),iface=\w+,name='([^']*)'(?:,index=(\d+))?", line)
            if not m:
                cur = None
                continue
            cur = Control(int(m[1]), m[2], int(m[3] or 0), "", [], [])
            controls[(cur.name, cur.index)] = cur
        elif cur is None:
            continue
        elif "; type=" in line:
            m = re.search(r"type=(\w+)", line)
            cur.type = m[1] if m else ""
        elif "; Item #" in line:
            m = re.search(r"'([^']*)'", line)
            if m:
                cur.items.append(m[1])
        elif line.strip().startswith(": values="):
            cur.values = line.split("=", 1)[1].strip().split(",")
    return controls


@dataclass
class StreamState:
    running: bool = False
    momentary_hz: float | None = None
    rates: list[int] = field(default_factory=list)
    channels: int | None = None


@dataclass
class HwParams:
    rate: int | None = None
    period_size: int | None = None
    buffer_size: int | None = None

    @property
    def period_ms(self) -> float | None:
        if self.rate and self.period_size:
            return 1000.0 * self.period_size / self.rate
        return None


def read_stream(card_id: str) -> tuple[StreamState, StreamState]:
    """(reproducción, captura) desde /proc/asound/<id>/stream0."""
    try:
        text = Path(f"/proc/asound/{card_id}/stream0").read_text()
    except OSError:
        return StreamState(), StreamState()
    parts = re.split(r"\n(?=Playback:|Capture:)", text)
    res = {"Playback": StreamState(), "Capture": StreamState()}
    for part in parts:
        head = part.strip().split(":", 1)[0]
        if head not in res:
            continue
        st = res[head]
        st.running = "Status: Running" in part
        m = re.search(r"Momentary freq = (\d+) Hz", part)
        st.momentary_hz = float(m[1]) if m else None
        m = re.search(r"Rates: ([\d, ]+)", part)
        st.rates = [int(r) for r in m[1].replace(" ", "").split(",") if r] if m else []
        m = re.search(r"Channels: (\d+)", part)
        st.channels = int(m[1]) if m else None
    return res["Playback"], res["Capture"]


def read_hw_params(card_id: str, direction: str = "p") -> HwParams:
    try:
        text = Path(f"/proc/asound/{card_id}/pcm0{direction}/sub0/hw_params").read_text()
    except OSError:
        return HwParams()
    def num(key: str) -> int | None:
        m = re.search(rf"^{key}: (\d+)", text, re.M)
        return int(m[1]) if m else None
    return HwParams(num("rate"), num("period_size"), num("buffer_size"))


# --- PipeWire --------------------------------------------------------------

def read_pw_clock() -> dict[str, str]:
    """Claves clock.* de la metadata 'settings' de PipeWire."""
    out = _run(["pw-metadata", "-n", "settings", "0"])
    return {m[1]: m[2] for m in re.finditer(r"key:'(clock\.[^']*)' value:'([^']*)'", out)}


@dataclass
class PwNodes:
    sink: str | None = None    # salidas (pro-output)
    source: str | None = None  # entradas (pro-input)


def find_pw_nodes() -> PwNodes:
    nodes = PwNodes()
    try:
        data = json.loads(_run(["pw-dump"], timeout=4.0) or "[]")
    except json.JSONDecodeError:
        return nodes
    for obj in data:
        props = (obj.get("info") or {}).get("props") or {}
        name = props.get("node.name", "")
        if "Komplete_Audio_6" not in name:
            continue
        cls = props.get("media.class", "")
        if cls == "Audio/Sink":
            nodes.sink = name
        elif cls == "Audio/Source":
            nodes.source = name
    return nodes


# --- Instantánea completa --------------------------------------------------

@dataclass
class Snapshot:
    usb: UsbInfo | None
    card_id: str | None
    clock_source: str | None = None
    clock_sources: list[str] = field(default_factory=list)
    clock_valid: dict[str, bool] = field(default_factory=dict)
    monitor: list[tuple[str, bool]] = field(default_factory=list)
    playback: StreamState = field(default_factory=StreamState)
    capture: StreamState = field(default_factory=StreamState)
    hw: HwParams = field(default_factory=HwParams)
    pw_clock: dict[str, str] = field(default_factory=dict)


def snapshot() -> Snapshot:
    usb = find_usb()
    card = find_card_id()
    snap = Snapshot(usb, card, pw_clock=read_pw_clock())
    if not card:
        return snap
    ctl = read_controls(card)
    for (name, idx), c in ctl.items():
        if name.endswith("Clock Source") and c.items:
            snap.clock_sources = c.items
            try:
                snap.clock_source = c.items[int(c.values[0])]
            except (IndexError, ValueError):
                pass
        elif name.endswith("Validity"):
            label = name.removesuffix(" Validity")
            snap.clock_valid[label] = bool(c.values) and c.values[0] == "on"
        elif name.startswith("Monitor Control"):
            for i, v in enumerate(c.values):
                label = f"{idx + 1}.{i + 1}" if len(c.values) > 1 else f"{idx + 1}"
                snap.monitor.append((label, v == "on"))
    snap.playback, snap.capture = read_stream(card)
    snap.hw = read_hw_params(card, "p")
    return snap


# --- Escucha directa (escritura) --------------------------------------------
#
# Ver NOTAS.md, «Escucha directa». La tarjeta tiene dos interruptores reales,
# uno por pareja de salidas (1-2 y 3-4), y dentro de cada pareja manda la
# última orden. snd-usb-audio solo manda los canales que cambian frente a su
# caché, que puede no coincidir con el aparato. Por eso cada cambio se hace en
# dos pasos: los dos canales de la pareja al valor contrario y después los dos
# al deseado. El segundo paso siempre llega entero y en orden (canal 1, canal 2),
# así que la última orden es la buena. El «general» no se usa nunca.

MONITOR_CONTROL = "Monitor Control Playback Switch"
PAIRS = {"1-2": (0, 1), "3-4": (2, 3)}  # posiciones en el control de 4 canales


def _monitor_numid(card_id: str) -> tuple[int, list[bool]] | None:
    c = read_controls(card_id).get((MONITOR_CONTROL, 0))
    if not c or len(c.values) != 4:
        return None
    return c.numid, [v == "on" for v in c.values]


def _cset(card_id: str, numid: int, values: list[bool]) -> bool:
    arg = ",".join("on" if v else "off" for v in values)
    r = subprocess.run(["amixer", "-q", "-c", card_id, "cset", f"numid={numid}", arg],
                       capture_output=True, timeout=2)
    return r.returncode == 0


def set_direct_monitor(card_id: str, pair: str, on: bool) -> bool:
    """Activa o apaga la escucha directa de una pareja de salidas ('1-2' o '3-4')."""
    found = _monitor_numid(card_id)
    if not found:
        return False
    numid, vals = found
    a, b = PAIRS[pair]
    vals[a] = vals[b] = not on
    if not _cset(card_id, numid, vals):
        return False
    vals[a] = vals[b] = on
    return _cset(card_id, numid, vals)


# --- Volumen por canal (PipeWire) -------------------------------------------
#
# La tarjeta no tiene volumen por hardware (sus Feature Units solo traen los
# mutes de la escucha directa), así que el volumen es el de PipeWire: la
# propiedad channelVolumes del nodo, lineal, un valor por canal AUX0-AUX5.
# Afecta a todo lo que entra o sale por la tarjeta, clientes JACK incluidos.
# WirePlumber ya la guarda entre sesiones (stream-properties): el panel no
# guarda nada, lee y escribe en PipeWire.

def node_id(name: str) -> int | None:
    out = _run(["pw-cli", "info", name])
    m = re.search(r"^\s*id:\s*(\d+)", out, re.M)
    return int(m[1]) if m else None


def read_volumes_full(nid: int, name: str) -> tuple[list[float], list[float]] | None:
    """(channelVolumes, softVolumes) del nodo, o None (ver read_channel_volumes)."""
    try:
        data = json.loads(_run(["pw-dump", str(nid)]) or "[]")
        obj = next((o for o in data if o.get("id") == nid), None)
        if obj is None or obj["info"]["props"].get("node.name") != name:
            return None
        for p in obj["info"]["params"].get("Props", []):
            if "channelVolumes" in p:
                ch = [float(v) for v in p["channelVolumes"]]
                return ch, [float(v) for v in p.get("softVolumes", ch)]
    except (json.JSONDecodeError, KeyError, TypeError):
        pass
    return None


def read_channel_volumes(nid: int, name: str) -> list[float] | None:
    """None si el nodo ya no existe o el id ahora es de otro nodo.

    Ojo: `pw-dump <id>` devuelve también los objetos que mencionan ese id (los
    puertos del nodo, por ejemplo), y no siempre en el mismo orden. Hay que
    escoger el objeto cuyo id es exactamente ese.
    """
    try:
        data = json.loads(_run(["pw-dump", str(nid)]) or "[]")
        obj = next((o for o in data if o.get("id") == nid), None)
        if obj is None or obj["info"]["props"].get("node.name") != name:
            return None
        for p in obj["info"]["params"].get("Props", []):
            if "channelVolumes" in p:
                return [float(v) for v in p["channelVolumes"]]
    except (json.JSONDecodeError, IndexError, KeyError, TypeError):
        pass
    return None


def set_channel_volumes(nid: int, volumes: list[float]) -> bool:
    """Escribe el volumen en channelVolumes Y en softVolumes.

    En las salidas pro-audio, PipeWire no pasa channelVolumes a softVolumes (que
    es el que se aplica de verdad); en las entradas sí. Escribir los dos con el
    mismo valor es seguro: no se multiplican (comprobado en la entrada 1).
    """
    vals = ", ".join(f"{max(0.0, min(1.0, v)):.6f}" for v in volumes)
    r = subprocess.run(["pw-cli", "set-param", str(nid), "Props",
                        f"{{ channelVolumes: [ {vals} ], softVolumes: [ {vals} ] }}"],
                       capture_output=True, timeout=2)
    return r.returncode == 0
