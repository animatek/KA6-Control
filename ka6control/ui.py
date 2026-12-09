"""Ventana principal del panel, con el aspecto del tema Animatek de Bitwig."""

from __future__ import annotations

import math
import re
from pathlib import Path
import time

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QGraphicsScene, QGraphicsView, QMainWindow, QMenu,
                               QSystemTrayIcon,
                               QPushButton, QSizePolicy,
                               QSlider,
                               QVBoxLayout, QWidget)

from . import device, softmon, state, subwoofer
from .meters import CHANNELS, MeterReader

# Paleta del tema «Animatek» de Bitwig (Bitwig-Mods/themes/animatek/generar.py)
G0, G1, G2, G3, G4, G5, G6 = "#0D0F13", "#14161C", "#1A1D25", "#1F232C", "#262B36", "#2E3340", "#33384A"
G7, G8 = "#3D4357", "#4A5168"
TXT, TXT_2, TXT_3, TXT_5 = "#E2E8F0", "#D0D6E0", "#9AA2B5", "#5A6375"
AZUL = "#2C7FFF"
AZUL_H = "#1C63D9"
AZUL_C = "#5C9DFF"
AMBAR = "#FD9A00"
VERDE = "#24B979"
ROJO = "#FF3B3B"
TURQUESA = "#22B8CF"
MORADO = "#8B6CFF"

# nombres de antes, para el resto del archivo
FONDO, TARJETA, BORDE, TEXTO, SUAVE = G0, G2, G5, TXT, TXT_3

# color de cada pareja de canales (como el color de pista de Bitwig)
PAIR_COLORS = (AMBAR, TURQUESA, MORADO)

DB_MIN = -60.0

CLOCK_NAMES = {"Internal Clock": "Interno", "External Clock (S/PDIF)": "S/PDIF"}


def es_num(x: float, dec: int = 0) -> str:
    """Número con formato español: 48.002 / 5,3."""
    s = f"{x:,.{dec}f}"
    return s.replace(",", "·").replace(".", ",").replace("·", ".")


def khz(hz: float) -> str:
    v = hz / 1000
    return f"{es_num(v, 1) if v % 1 else es_num(v)} kHz"


def _small(w: QWidget, k: float) -> QFont:
    f = QFont(w.font())
    f.setPointSizeF(w.font().pointSizeF() * k)
    return f


# --- Medidor (como el de Bitwig) --------------------------------------------

METER_TOP = 14  # alto del aviso de saturación + hueco; la escala se alinea con esto


class Meter(QWidget):
    """Barra en degradado verde-ámbar-rojo, pico en rojo y aviso de saturación."""

    HOLD_S = 1.5
    FALL_DB_PER_S = 30.0

    def __init__(self, label: str, parent=None):
        super().__init__(parent)
        self.label = label
        self.db = DB_MIN
        self.peak_db = DB_MIN
        self.peak_t = 0.0
        self.clip = False
        self.on_peak = None  # callback(peak_db) para la fila de valores
        self._last = time.monotonic()
        self.setMinimumSize(30, 200)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def feed(self, linear: float) -> None:
        now = time.monotonic()
        dt = now - self._last
        self._last = now
        new_db = 20 * math.log10(linear) if linear > 1e-6 else DB_MIN
        new_db = max(DB_MIN, min(0.0, new_db))
        self.db = max(new_db, self.db - self.FALL_DB_PER_S * dt)
        old_peak = self.peak_db
        if new_db >= self.peak_db or now - self.peak_t > self.HOLD_S:
            self.peak_db, self.peak_t = new_db, now
        if linear >= 0.999:
            self.clip = True
        if self.on_peak and round(old_peak, 1) != round(self.peak_db, 1):
            self.on_peak(self.peak_db)
        self.update()

    def mousePressEvent(self, _ev) -> None:  # clic: borra el aviso de saturación
        self.clip = False
        self.update()

    def bar_rect(self) -> QRectF:
        return QRectF(0, METER_TOP, self.width(), self.height() - METER_TOP)

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        bar = self.bar_rect()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ROJO if self.clip else G3))
        p.drawRect(QRectF(0, 0, bar.width(), METER_TOP - 4))
        p.setBrush(QColor(G1))
        p.drawRect(bar)
        if self.db > DB_MIN:
            g = QLinearGradient(0, bar.bottom(), 0, bar.top())
            g.setColorAt(0.0, QColor("#1E7F78"))   # verde azulado abajo, como Bitwig
            g.setColorAt(0.45, QColor(VERDE))
            g.setColorAt(0.80, QColor(VERDE))
            g.setColorAt(0.88, QColor(AMBAR))
            g.setColorAt(1.0, QColor(ROJO))
            y = bar.top() + bar.height() * (self.db / DB_MIN)
            p.setBrush(g)
            p.drawRect(QRectF(bar.left() + 3, y, bar.width() - 6, bar.bottom() - y))
        if self.peak_db > DB_MIN:
            y = bar.top() + bar.height() * (self.peak_db / DB_MIN)
            p.setBrush(QColor(ROJO))
            p.drawRect(QRectF(bar.left() + 3, y - 1, bar.width() - 6, 2))


class DbScale(QWidget):
    """Escala de dB, en positivo como en Bitwig, alineada con la barra del medidor."""

    def __init__(self, meter: "Meter | None" = None, parent=None):
        super().__init__(parent)
        self.meter = meter
        self.setFixedWidth(34)
        self.setMinimumHeight(200)

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.setFont(_small(self, 0.72))
        if self.meter is not None:
            dy = self.meter.mapToGlobal(QPoint(0, 0)).y() - self.mapToGlobal(QPoint(0, 0)).y()
            top, bar_h = dy + METER_TOP, self.meter.height() - METER_TOP
        else:
            top, bar_h = METER_TOP, self.height() - METER_TOP
        for db in (0, -6, -12, -18, -24, -30, -36, -48, -60):
            y = top + bar_h * (db / DB_MIN)
            p.setPen(QColor(TXT_3))
            p.drawText(QRectF(0, y - 10, self.width() - 8, 20),
                       Qt.AlignRight | Qt.AlignVCenter, str(-db))
            p.setPen(QColor(G7))
            p.drawLine(self.width() - 5, int(y), self.width() - 1, int(y))


# --- Fader ------------------------------------------------------------------

FADER_MIN = -600  # décimas de dB; el tope de abajo es silencio


def fader_to_linear(v: int) -> float:
    return 0.0 if v <= FADER_MIN else 10 ** (v / 200)


def linear_to_fader(lin: float) -> int:
    if lin <= 1e-6:
        return FADER_MIN
    return max(FADER_MIN + 1, min(0, round(200 * math.log10(lin))))


def fader_text(v: int) -> str:
    return "-∞" if v <= FADER_MIN else f"{es_num(v / 10, 1)} dB"


class Fader(QSlider):
    """Fader en dB. En vertical se dibuja como la caja de volumen de Bitwig y se
    arrastra arriba y abajo (relativo, sin saltos; Mayús: fino). Doble clic: 0 dB.
    En horizontal usa el estilo normal de la hoja de estilos."""

    def __init__(self, parent=None):
        super().__init__(Qt.Vertical, parent)
        self.setRange(FADER_MIN, 0)
        self.setSingleStep(5)
        self.setPageStep(30)
        self.setValue(0)
        self.setCursor(Qt.SizeVerCursor)
        self._drag_y: float | None = None
        self._drag_v = 0

    def _vertical(self) -> bool:
        return self.orientation() == Qt.Vertical

    def mouseDoubleClickEvent(self, _ev) -> None:
        self.setValue(0)

    def mousePressEvent(self, ev) -> None:
        if not self._vertical():
            return super().mousePressEvent(ev)
        if ev.button() == Qt.LeftButton:
            self._drag_y, self._drag_v = ev.position().y(), self.value()
            self.setSliderDown(True)

    def mouseMoveEvent(self, ev) -> None:
        if not self._vertical():
            return super().mouseMoveEvent(ev)
        if self._drag_y is None:
            return
        span = max(60.0, self.height() - 8)
        k = 0.25 if ev.modifiers() & Qt.ShiftModifier else 1.0
        dv = (self._drag_y - ev.position().y()) / span * (-FADER_MIN) * k
        self.setValue(int(round(self._drag_v + dv)))

    def mouseReleaseEvent(self, ev) -> None:
        if not self._vertical():
            return super().mouseReleaseEvent(ev)
        self._drag_y = None
        self.setSliderDown(False)

    def paintEvent(self, ev) -> None:
        if not self._vertical():
            return super().paintEvent(ev)
        p = QPainter(self)
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        p.setPen(QColor(G5))
        p.setBrush(QColor(G0))
        p.drawRect(r)
        frac = (self.value() - FADER_MIN) / -FADER_MIN
        inner = r.adjusted(3, 3, -3, -3)
        y = inner.bottom() - inner.height() * frac
        on = self.isEnabled()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#163563" if on else G3))
        p.drawRect(QRectF(inner.left(), y, inner.width(), inner.bottom() - y))
        p.setBrush(QColor(AZUL_C if on else G7))
        p.drawRect(QRectF(inner.left(), y - 1, inner.width(), 2))


class ValueRow(QWidget):
    """Fila de valores de Bitwig: pico a la izquierda, fader en azul a la derecha."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.peak = "-∞"
        self.fader = fader_text(0)
        self.setFixedHeight(26)

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.setFont(_small(self, 0.72))
        r = QRectF(4, 0, self.width() - 8, self.height())
        fm = p.fontMetrics()
        if fm.horizontalAdvance(self.peak + self.fader) + 8 <= r.width():
            # si no caben los dos, manda el del fader
            p.setPen(QColor(TXT_3))
            p.drawText(r, Qt.AlignLeft | Qt.AlignVCenter, self.peak)
        p.setPen(QColor(AZUL_C))
        p.drawText(r, Qt.AlignRight | Qt.AlignVCenter, self.fader)
        p.setPen(QColor(G5))
        p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)


class HeadButton(QPushButton):
    """Cabecera de color del canal, que es su mute: nombre arriba y número
    debajo; silenciada se vuelve gris y pone MUTE en lugar del número."""

    def __init__(self, n: int, name: str | None, color: str, parent=None):
        super().__init__(parent)
        self.n, self.name, self.color = n, name, color
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Clic: mute (silencia el canal y recuerda su nivel)")
        self.setFixedHeight(48)
        self.setMinimumWidth(36)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        muted, on = self.isChecked(), self.isEnabled()
        bg = QColor(G4 if muted or not on else self.color)
        if self.underMouse() and on:
            bg = bg.lighter(112)
        p.fillRect(self.rect(), bg)
        ink = QColor(TXT_3 if muted else (G0 if on else TXT_5))
        top = QRectF(0, 2, self.width(), self.height() * 0.55)
        bottom = QRectF(0, self.height() * 0.52, self.width(), self.height() * 0.45)
        f = QFont(self.font())
        f.setPointSizeF(13)
        f.setWeight(QFont.ExtraBold)
        p.setFont(f)
        p.setPen(ink)
        label = p.fontMetrics().elidedText(self.name or str(self.n), Qt.ElideRight,
                                           self.width() - 4)
        p.drawText(top if self.name or muted else self.rect(), Qt.AlignCenter, label)
        f.setPointSizeF(11)
        f.setWeight(QFont.Bold if muted else QFont.DemiBold)
        p.setFont(f)
        if muted:
            p.setPen(QColor(AMBAR))
            p.drawText(bottom, Qt.AlignCenter, "MUTE")
        elif self.name:
            p.drawText(bottom, Qt.AlignCenter, str(self.n))


class Strip(QFrame):
    """Un canal como en el mezclador de Bitwig: cabecera de color (que hace de
    mute), medidor, fila de valores, fader de caja y franja de color abajo."""

    def __init__(self, n: int, name: str | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("strip")
        color = PAIR_COLORS[(n - 1) // 2 % len(PAIR_COLORS)]
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        foot = QFrame()  # franja de color de abajo; se apaga con el mute
        foot.setFixedHeight(4)
        foot.setStyleSheet(f"background: {color}; border: none;")
        # la cabecera de color es también el mute (como apagar una pista en Bitwig)
        self.mute = HeadButton(n, name, color)
        self.mute.toggled.connect(lambda on: foot.setStyleSheet(
            f"background: {G5 if on else color}; border: none;"))
        lay.addWidget(self.mute)
        self.meter = Meter(str(n))
        lay.addWidget(self.meter, 1)
        self.value = ValueRow()
        lay.addWidget(self.value)
        self.fader = Fader()
        self.fader.setFixedHeight(96)
        self.fader.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.fader.setToolTip("Arrastra arriba o abajo (Mayús: fino). Doble clic: 0 dB.")
        fbox = QHBoxLayout()
        fbox.setContentsMargins(6, 0, 6, 0)
        fbox.addWidget(self.fader)
        lay.addLayout(fbox)
        lay.addWidget(foot)
        self.meter.on_peak = self._peak
        self.fader.valueChanged.connect(self._fader)

    def _peak(self, db: float) -> None:
        self.value.peak = "-∞" if db <= DB_MIN else es_num(db, 1)
        self.value.update()

    def _fader(self, v: int) -> None:
        self.value.fader = fader_text(v)
        self.value.update()
        self.fader.update()


# nombre de cada pareja en la cabecera (None: solo el número)
OUT_NAMES = ("Monitores", "Monitores", "Subwoofer", "Subwoofer", None, None)
IN_NAMES = ("System", "System", None, None, None, None)


def meter_group(title: str, names=(None,) * CHANNELS
                ) -> tuple[QFrame, list[Strip], list[QPushButton]]:
    """Canales con medidor, mute y fader, y un botón «Estéreo» debajo de cada pareja."""
    box = card(title)
    grid = QGridLayout()
    grid.setHorizontalSpacing(4)
    grid.setVerticalSpacing(6)
    strips = [Strip(i + 1, names[i]) for i in range(CHANNELS)]
    grid.addWidget(DbScale(strips[0].meter), 0, 0)
    for i, st in enumerate(strips):
        grid.addWidget(st, 0, i + 1)
    links = []
    for k in range(CHANNELS // 2):
        b = QPushButton("Estéreo")
        b.setObjectName("link")
        b.setCheckable(True)
        b.setCursor(Qt.PointingHandCursor)
        b.setToolTip(f"Enlaza {2 * k + 1} y {2 * k + 2}: un fader y un mute para los dos")
        grid.addWidget(b, 1, 2 * k + 1, 1, 2)
        links.append(b)
    grid.setRowStretch(0, 1)
    box.layout().addLayout(grid, 1)
    return box, strips, links


# --- Tarjetas de información ----------------------------------------------

class Card(QFrame):
    """Panel plano de Bitwig: barra de título a todo el ancho y un cuerpo con
    margen. `layout()` devuelve el del cuerpo, que es donde van los contenidos."""

    def __init__(self, title: str):
        super().__init__()
        self.setObjectName("card")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        t = QLabel(title)
        t.setObjectName("cardTitle")
        outer.addWidget(t)
        body = QWidget()
        self._body = QVBoxLayout(body)
        self._body.setContentsMargins(16, 12, 16, 14)
        self._body.setSpacing(10)
        outer.addWidget(body, 1)

    def layout(self):  # noqa: D401 - los contenidos van al cuerpo
        return self._body


def card(title: str) -> QFrame:
    return Card(title)


class InfoGrid(QGridLayout):
    """Filas «clave: valor» actualizables."""

    def __init__(self):
        super().__init__()
        self.setHorizontalSpacing(18)
        self.setVerticalSpacing(8)
        self._vals: dict[str, QLabel] = {}
        self._keys: list[QLabel] = []
        self.setColumnStretch(1, 1)  # el hueco que sobre, para los valores

    def row(self, key: str, label: str) -> None:
        r = self.rowCount()
        k = QLabel(label)
        k.setObjectName("key")
        v = QLabel("—")
        v.setObjectName("val")
        v.setTextFormat(Qt.RichText)
        self.addWidget(k, r, 0, Qt.AlignTop)
        self._keys.append(k)
        self.addWidget(v, r, 1)
        self._vals[key] = v

    def set(self, key: str, text: str) -> None:
        self._vals[key].setText(text)


def dot(ok: bool | None, yes: str = "sí", no: str = "no",
        off_is_bad: bool = True) -> str:
    col = SUAVE if ok is None else (VERDE if ok else (ROJO if off_is_bad else SUAVE))
    word = "—" if ok is None else (yes if ok else no)
    return f'<span style="color:{col}">●</span> {word}'


# --- Ventana ---------------------------------------------------------------

STYLE = f"""
QWidget {{ background: {G0}; color: {TXT}; font-family: Inter; font-size: 15pt; }}
QToolTip {{ background: {G3}; color: {TXT}; border: 1px solid {G5}; }}
QFrame#card {{ background: {G2}; border: 1px solid {G0}; border-radius: 4px; }}
QFrame#card QLabel, QFrame#card QWidget {{ background: transparent; }}
QLabel#cardTitle {{ background: {G4}; color: {TXT_2}; font-weight: 700; font-size: 13pt;
                    padding: 6px 16px; border-bottom: 1px solid {G0};
                    border-top-left-radius: 4px; border-top-right-radius: 4px; }}
QFrame#strip {{ background: {G3}; border: 1px solid {G0}; }}
QLabel#stripHead {{ color: {G0}; font-weight: 800; font-size: 13pt; padding: 3px 0; }}
QLabel#key {{ color: {TXT_3}; }}
QLabel#val {{ font-weight: 600; }}
QLabel#title {{ font-size: 22pt; font-weight: 800; color: {TXT}; }}
QLabel#status {{ color: {TXT_3}; }}
QLabel#note {{ color: {TXT_3}; font-size: 13pt; }}
QPushButton {{ background: {G4}; color: {TXT_2}; border: 1px solid {G0}; border-radius: 3px;
               padding: 5px 12px; font-weight: 700; }}
QPushButton:hover {{ background: {G5}; }}
QPushButton:disabled {{ color: {TXT_5}; background: {G3}; }}
QPushButton#toggle {{ min-width: 130px; padding: 7px 18px; }}
QPushButton#toggle:checked, QPushButton#mode:checked, QPushButton#link:checked {{
               background: {AZUL}; color: white; border-color: {AZUL_H}; }}
QPushButton#link {{ font-size: 12pt; padding: 3px 8px; }}
QLabel#faderValue {{ color: {AZUL_C}; font-size: 13pt; font-weight: 600; }}
QSlider::groove:horizontal {{ background: {G0}; height: 6px; border: 1px solid {G5}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {AZUL}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {G7}; border: 1px solid {TXT_3};
                              width: 12px; height: 20px; margin: -8px 0; border-radius: 2px; }}
QSlider::groove:horizontal:disabled {{ border-color: {G4}; }}
QSlider::sub-page:horizontal:disabled {{ background: {G5}; }}
"""


def logo_label(size: int) -> QLabel:
    """El logo de Animatek (el SVG azul de UZZ-VCV-RACK), nítido en pantallas HiDPI."""
    lab = QLabel()
    path = Path(__file__).with_name("logo.svg")
    r = QSvgRenderer(str(path))
    if r.isValid():
        dpr = QApplication.instance().devicePixelRatio() if QApplication.instance() else 1.0
        pm = QPixmap(int(size * dpr), int(size * dpr))
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        r.render(p)
        p.end()
        pm.setDevicePixelRatio(dpr)
        lab.setPixmap(pm)
    lab.setFixedSize(size, size)
    lab.setToolTip("Animatek")
    return lab


DESIGN_W, DESIGN_H = 1510, 920  # tamaño del bloque sin escalar


class ScaledView(QGraphicsView):
    """Enseña el panel entero escalado a la ventana, manteniendo la proporción
    (lo que sobra por un lado queda en el color de fondo). Los widgets siguen
    siendo widgets normales: el ratón y el teclado llegan igual."""

    def __init__(self, block: QWidget, parent=None):
        super().__init__(parent)
        self.block = block
        self.setScene(QGraphicsScene(self))
        self.proxy = self.scene().addWidget(block)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.NoFrame)
        self.setBackgroundBrush(QColor(G0))
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing
                            | QPainter.SmoothPixmapTransform)
        self.setAlignment(Qt.AlignCenter)

    def set_block_size(self) -> None:
        want = QSize(DESIGN_W, DESIGN_H).expandedTo(self.block.minimumSizeHint())
        if self.block.size() != want:
            self.block.resize(want)
            self.scene().setSceneRect(QRectF(0, 0, want.width(), want.height()))
        self.fit()

    def fit(self) -> None:
        self.fitInView(self.scene().sceneRect(), Qt.KeepAspectRatio)

    def resizeEvent(self, ev) -> None:
        super().resizeEvent(ev)
        self.fit()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("KA6 Control")
        # el panel es un bloque de tamaño fijo (DESIGN) que se escala entero con la
        # ventana, como el de un plugin: ni barras ni recuadros que se recolocan
        root = QWidget()
        root.setObjectName("root")
        root.setStyleSheet(STYLE)  # va dentro de una escena: no hereda de la ventana
        f = QFont(root.font())
        f.setPointSize(15)
        root.setFont(f)
        self.root = root
        v = QVBoxLayout(root)
        v.setContentsMargins(24, 20, 24, 24)
        v.setSpacing(18)
        self.view = ScaledView(root)
        self.setCentralWidget(self.view)
        self.setMinimumSize(320, 200)
        self.setup_tray()

        # cabecera (arriba, siempre visible)
        head = QHBoxLayout()
        title = QLabel("Komplete Audio 6")
        title.setObjectName("title")
        self.status = QLabel()
        self.status.setObjectName("status")
        self.status.setTextFormat(Qt.RichText)
        self.status.setWordWrap(True)  # en ventana estrecha baja de línea
        self.status.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        head.setSpacing(14)
        head.addWidget(logo_label(40))
        head.addWidget(title)
        head.addWidget(self.status, 1)  # con todo el hueco: solo baja de línea si no cabe
        v.addLayout(head)

        # fila de información

        c = card("Reloj")
        self.g_clock = InfoGrid()
        self.g_clock.row("src", "Fuente")
        self.g_clock.row("int", "Interno válido")
        self.g_clock.row("spdif", "S/PDIF válido")
        c.layout().addLayout(self.g_clock)
        c.layout().addStretch(1)
        leftw = QWidget()
        left = QVBoxLayout(leftw)
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(18)
        left.addWidget(c, 1)

        c = card("Subwoofer")
        row = QHBoxLayout()
        k = QLabel("Corte")
        k.setObjectName("key")
        self.sub_cut = QSlider(Qt.Horizontal)
        self.sub_cut.setObjectName("level")
        self.sub_cut.setRange(subwoofer.MIN_HZ // 5, subwoofer.MAX_HZ // 5)  # pasos de 5 Hz
        self.sub_cut.setPageStep(2)
        self.sub_cut.setMinimumWidth(100)
        self.sub_cut.setCursor(Qt.PointingHandCursor)
        self.sub_cut.setToolTip("Paso bajo del subwoofer. Cambia en caliente;\n"
                                "al soltar se guarda en 50-komplete-sub.conf.")
        self.sub_value = QLabel("—")
        self.sub_value.setObjectName("faderValue")
        self.sub_value.setMinimumWidth(64)
        row.addWidget(k)
        row.addWidget(self.sub_cut, 1)
        row.addWidget(self.sub_value)
        c.layout().addLayout(row)
        row = QHBoxLayout()
        k = QLabel("Volumen")
        k.setObjectName("key")
        self.sub_vol = Fader()
        self.sub_vol.setOrientation(Qt.Horizontal)
        self.sub_vol.setObjectName("level")
        self.sub_vol.setMinimumWidth(100)
        self.sub_vol.setToolTip("Volumen de la salida «Subwoofer». Doble clic: 0 dB.")
        self.sub_vol_value = QLabel("—")
        self.sub_vol_value.setObjectName("faderValue")
        self.sub_vol_value.setMinimumWidth(64)
        row.addWidget(k)
        row.addWidget(self.sub_vol, 1)
        row.addWidget(self.sub_vol_value)
        c.layout().addLayout(row)
        self.sub_vol.valueChanged.connect(self.on_sub_vol)
        self.sub_vol_node: tuple[int, str] | None = None
        self.sub_cut.valueChanged.connect(self.on_sub_cut)
        self.sub_cut.sliderReleased.connect(self.save_sub_cut)
        self.sub_node: int | None = None
        left.addWidget(c)

        c = card("Frecuencia y latencia")
        self.g_rate = InfoGrid()
        self.g_rate.row("real", "Real (salida / entrada)")
        self.g_rate.row("hw", "Tarjeta")
        self.g_rate.row("pw", "PipeWire")
        self.g_rate.row("rates", "Admite")
        c.layout().addLayout(self.g_rate)
        c.layout().addStretch(1)
        freq_card = c

        c = card("Escucha de las entradas 1-2")
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(10)
        k = QLabel("Modo")
        k.setObjectName("key")
        grid.addWidget(k, 0, 0)
        modes = QHBoxLayout()
        modes.setSpacing(6)
        self.mode_btns: dict[str, QPushButton] = {}
        for mode, text in (("hardware", "Hardware"), ("software", "Software")):
            b = QPushButton(text)
            b.setObjectName("mode")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _c, m=mode: self.on_mode(m))
            modes.addWidget(b)
            self.mode_btns[mode] = b
        grid.addLayout(modes, 0, 1)
        self.monitor_btns: dict[str, QPushButton] = {}
        for r, pair in enumerate(device.PAIRS, start=1):
            k = QLabel(f"Salidas {pair}")
            k.setObjectName("key")
            b = QPushButton()
            b.setObjectName("toggle")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.toggled.connect(lambda on, pr=pair: self.on_monitor_toggled(pr, on))
            grid.addWidget(k, r, 0)
            grid.addWidget(b, r, 1)
            self.monitor_btns[pair] = b
        k = QLabel("Nivel")
        k.setObjectName("key")
        grid.addWidget(k, 3, 0)
        lvl = QHBoxLayout()
        self.level = QSlider(Qt.Horizontal)
        self.level.setObjectName("level")
        self.level.setRange(FADER_MIN, 0)
        self.level.setSingleStep(5)
        self.level.setPageStep(30)
        self.level.setCursor(Qt.PointingHandCursor)
        self.level_value = QLabel(fader_text(0))
        self.level_value.setObjectName("faderValue")
        self.level_value.setMinimumWidth(80)
        lvl.addWidget(self.level, 1)
        lvl.addWidget(self.level_value)
        grid.addLayout(lvl, 3, 1)
        self.level.valueChanged.connect(self.on_level)
        self.level.sliderReleased.connect(lambda: state.save(self.state))
        c.layout().addLayout(grid)
        self.monitor_note = QLabel()
        self.monitor_note.setObjectName("note")
        c.layout().addWidget(self.monitor_note)
        c.layout().addStretch(1)
        esc_card = c
        self.info_grid = QGridLayout()
        self.info_grid.setSpacing(18)
        v.addLayout(self.info_grid)

        # medidores
        self.meter_grid = QGridLayout()
        self.meter_grid.setSpacing(18)
        box_in, self.s_in, self.l_in = meter_group("Entradas", IN_NAMES)
        box_out, self.s_out, self.l_out = meter_group("Salidas", OUT_NAMES)
        self._linking = False
        self.m_in = [st.meter for st in self.s_in]
        self.m_out = [st.meter for st in self.s_out]
        # volumen: nodo de PipeWire de cada lado, y escritura agrupada cada 40 ms
        self.vol_nodes: dict[str, tuple[int, str] | None] = {"in": None, "out": None}
        self.vol_pending: set[str] = set()
        self.vol_timer = QTimer(self)
        self.vol_timer.setSingleShot(True)
        self.vol_timer.setInterval(40)
        self.vol_timer.timeout.connect(self.flush_volumes)
        for st in self.s_in:
            st.fader.setToolTip("Volumen de lo que recibe el ordenador (Bitwig, OBS…\n"
                                "y la escucha por software). No cambia la escucha por\n"
                                "hardware: esa va por dentro de la tarjeta.")
        for side, strips in (("in", self.s_in), ("out", self.s_out)):
            for i, st in enumerate(strips):
                st.fader.valueChanged.connect(lambda v, sd=side, ch=i: self.on_fader_moved(sd, ch, v))
                st.mute.toggled.connect(lambda on, sd=side, ch=i: self.on_mute(sd, ch, on))
        for side, links in (("in", self.l_in), ("out", self.l_out)):
            for k, b in enumerate(links):
                b.toggled.connect(lambda on, sd=side, kk=k: self.on_link(sd, kk, on))
        v.addLayout(self.meter_grid, 1)
        self._flow = (leftw, freq_card, esc_card, box_in, box_out)
        # «Frecuencia» puede partir sus textos, pero solo cuando ya está sola en su
        # fila y aun así no cabe (ventana muy estrecha); ver freq_natural
        for lab in self.g_rate._vals.values():
            lab.setWordWrap(True)
        self._placed = False
        self.place()

        self.readers: list[MeterReader] = []
        self.connected = False
        self.card_id: str | None = None
        self.state = state.load()
        if self.state["ventana"]:
            self.resize(*self.state["ventana"])
        else:  # la primera vez, el 85 % del tamaño de diseño (sin pasarse de la pantalla)
            avail = self.screen().availableGeometry().size()
            k = min(0.85, avail.width() / DESIGN_W, avail.height() / DESIGN_H)
            self.resize(int(DESIGN_W * k), int(DESIGN_H * k))
        self._applying = False
        self._sync_mutes()
        self._sync_links()
        self._seen_card = False  # la primera conexión no reinicia la escucha
        self.sw_nodes: dict[str, int] = {}  # pareja -> id del nodo del pw-loopback
        self._tick = 0
        self._sync_monitor_buttons()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)
        self.refresh()

    # -- medidores --
    def start_meters(self) -> None:
        self.stop_meters()
        nodes = device.find_pw_nodes()
        if nodes.source:
            r = MeterReader(nodes.source, monitor=False, parent=self)
            r.levels.connect(lambda lv: [m.feed(x) for m, x in zip(self.m_in, lv)])
            self.readers.append(r)
        if nodes.sink:
            r = MeterReader(nodes.sink, monitor=True, parent=self)
            r.levels.connect(lambda lv: [m.feed(x) for m, x in zip(self.m_out, lv)])
            self.readers.append(r)
        for r in self.readers:
            r.start()

    def stop_meters(self) -> None:
        for r in self.readers:
            r.stop()
        self.readers.clear()

    # -- volumen --
    def find_volume_nodes(self) -> None:
        nodes = device.find_pw_nodes()
        def pair(name: str | None) -> tuple[int, str] | None:
            nid = device.node_id(name) if name else None
            return (nid, name) if nid is not None and name else None
        self.vol_nodes = {"in": pair(nodes.source), "out": pair(nodes.sink)}

    # -- subwoofer --
    def read_sub_cut(self) -> None:
        if self.sub_cut.isSliderDown():
            return
        found = subwoofer.read_cutoff()
        was = self._applying
        self._applying = True
        if found is None:
            self.sub_node = None
            self.sub_cut.setEnabled(False)
            self.sub_value.setText("—")
        else:
            self.sub_node, hz = found
            self.sub_cut.setEnabled(True)
            self.sub_cut.setValue(round(hz / 5))
            self.sub_value.setText(f"{round(hz)} Hz")
        self._applying = was

    def read_sub_vol(self) -> None:
        if self.sub_vol.isSliderDown():
            return
        node = self.sub_vol_node
        full = device.read_volumes_full(*node) if node else None
        if full is None:
            nid = device.node_id(subwoofer.NODE_NAME)
            node = (nid, subwoofer.NODE_NAME) if nid is not None else None
            full = device.read_volumes_full(*node) if node else None
        self.sub_vol_node = node if full else None
        was = self._applying
        self._applying = True
        self.sub_vol.setEnabled(full is not None)
        if full:
            if any(abs(c - sv) > 1e-4 for c, sv in zip(*full)):
                device.set_channel_volumes(node[0], full[0])
            v = linear_to_fader(max(full[0]))
            self.sub_vol.setValue(v)
            self.sub_vol_value.setText(fader_text(v))
        else:
            self.sub_vol_value.setText("—")
        self._applying = was

    def on_sub_vol(self, v: int) -> None:
        self.sub_vol_value.setText(fader_text(v))
        if self._applying or self.sub_vol_node is None:
            return
        device.set_channel_volumes(self.sub_vol_node[0], [fader_to_linear(v)] * 2)

    def on_sub_cut(self, v: int) -> None:
        self.sub_value.setText(f"{v * 5} Hz")
        if self._applying or self.sub_node is None:
            return
        subwoofer.set_live(self.sub_node, v * 5)
        if not self.sub_cut.isSliderDown():  # teclado o clic en la barra
            self.save_sub_cut()

    def save_sub_cut(self) -> None:
        if self.sub_node is not None:
            subwoofer.save(self.sub_cut.value() * 5)

    # -- enlace estéreo --
    def _strips(self, side: str) -> list[Strip]:
        return self.s_in if side == "in" else self.s_out

    def _linked(self, side: str, ch: int) -> bool:
        return self.state["enlace"][side][ch // 2]

    def _sync_links(self) -> None:
        was = self._applying
        self._applying = True
        for side, links in (("in", self.l_in), ("out", self.l_out)):
            for k, b in enumerate(links):
                b.setChecked(self.state["enlace"][side][k])
        self._applying = was

    def on_link(self, side: str, k: int, on: bool) -> None:
        if self._applying:
            return
        self.state["enlace"][side][k] = on
        state.save(self.state)
        if on:  # el derecho copia el nivel y el mute del izquierdo
            left, right = 2 * k, 2 * k + 1
            strips = self._strips(side)
            if self.state["mute"][side][right] != self.state["mute"][side][left]:
                self.set_mutes(side, [right], self.state["mute"][side][left])
            strips[right].fader.setValue(strips[left].fader.value())

    def on_fader_moved(self, side: str, ch: int, v: int) -> None:
        if not self._applying and not self._linking and self._linked(side, ch):
            self._linking = True
            self._strips(side)[ch ^ 1].fader.setValue(v)
            self._linking = False
        self.on_fader(side)

    def on_fader(self, side: str) -> None:
        if self._applying:
            return
        self.vol_pending.add(side)
        if not self.vol_timer.isActive():
            self.vol_timer.start()

    def flush_volumes(self) -> None:
        for side in list(self.vol_pending):
            node = self.vol_nodes.get(side)
            strips = self.s_in if side == "in" else self.s_out
            muted = self.state["mute"][side]
            current = device.read_channel_volumes(*node) if node is not None else None
            if current is not None:
                # solo cambian los canales cuyo fader se ha movido; el resto
                # conserva su valor exacto (el fader redondea a 0,1 dB).
                # En mute, el fader cambia el nivel al que volverá, no el actual.
                new = []
                for i, (v, st) in enumerate(zip(current, strips)):
                    if muted[i]:
                        lm = self.state["nivel_mute"][side][i]
                        if linear_to_fader(lm) != st.fader.value():
                            self.state["nivel_mute"][side][i] = fader_to_linear(st.fader.value())
                        new.append(0.0)
                    elif linear_to_fader(v) == st.fader.value():
                        new.append(v)
                    else:
                        new.append(fader_to_linear(st.fader.value()))
                device.set_channel_volumes(node[0], new)
                if any(muted):
                    state.save(self.state)
        self.vol_pending.clear()

    # -- mute --
    def _sync_mutes(self) -> None:
        """Botones M y, en los canales en mute, el fader con su nivel guardado."""
        was = self._applying
        self._applying = True
        for side, strips in (("in", self.s_in), ("out", self.s_out)):
            for i, st in enumerate(strips):
                m = self.state["mute"][side][i]
                st.mute.setChecked(m)
                if m:
                    st.fader.setValue(linear_to_fader(self.state["nivel_mute"][side][i]))
        self._applying = was

    def apply_mutes(self) -> None:
        """Al conectar: los canales en mute, a cero en PipeWire."""
        for side in ("in", "out"):
            muted = self.state["mute"][side]
            node = self.vol_nodes.get(side)
            if not any(muted) or node is None:
                continue
            cur = device.read_channel_volumes(*node)
            if cur is not None:
                device.set_channel_volumes(node[0], [0.0 if m else v for v, m in zip(cur, muted)])

    def on_mute(self, side: str, ch: int, on: bool) -> None:
        if self._applying:
            return
        chans = [ch, ch ^ 1] if self._linked(side, ch) else [ch]
        self.set_mutes(side, chans, on)

    def set_mutes(self, side: str, chans: list[int], on: bool) -> None:
        node = self.vol_nodes.get(side)
        cur = device.read_channel_volumes(*node) if node is not None else None
        if cur is None:
            self._sync_mutes()
            return
        strips = self._strips(side)
        for ch in chans:
            if self.state["mute"][side][ch] == on:
                continue
            if on:
                # guarda el nivel exacto; si ya estaba a cero, el del fader
                keep = cur[ch] if cur[ch] > 1e-6 else fader_to_linear(strips[ch].fader.value())
                self.state["nivel_mute"][side][ch] = keep
                cur[ch] = 0.0
            else:
                cur[ch] = self.state["nivel_mute"][side][ch]
            self.state["mute"][side][ch] = on
        device.set_channel_volumes(node[0], cur)
        state.save(self.state)
        self._sync_mutes()

    def read_volumes(self) -> None:
        """Pone los faders como estén en PipeWire (por si se cambian desde KDE)."""
        self._applying = True
        for side, strips in (("in", self.s_in), ("out", self.s_out)):
            node = self.vol_nodes.get(side)
            full = device.read_volumes_full(*node) if node is not None else None
            if full is None:  # PipeWire reiniciado o nodo nuevo: buscarlo otra vez
                self.find_volume_nodes()
                node = self.vol_nodes.get(side)
                full = device.read_volumes_full(*node) if node is not None else None
            vols = full[0] if full else None
            if full and any(abs(c - sv) > 1e-4 for c, sv in zip(*full)) \
                    and side not in self.vol_pending:
                # KDE o WirePlumber solo han cambiado channelVolumes: aplicarlo de verdad
                device.set_channel_volumes(node[0], full[0])
            for i, st in enumerate(strips):
                st.fader.setEnabled(vols is not None)
                st.mute.setEnabled(vols is not None)
                if vols is None or i >= len(vols) or st.fader.isSliderDown() \
                        or side in self.vol_pending:
                    continue
                if self.state["mute"][side][i]:
                    if vols[i] > 1e-6:
                        # alguien lo ha subido desde fuera (KDE): ya no está en mute
                        self.state["mute"][side][i] = False
                        st.mute.setChecked(False)
                        state.save(self.state)
                    else:
                        continue  # el fader enseña el nivel guardado
                st.fader.setValue(linear_to_fader(vols[i]))
        self._applying = False

    # -- escucha directa --
    def _software(self) -> bool:
        return self.state["modo"] == "software"

    def _sync_monitor_buttons(self) -> None:
        self._applying = True
        ok = self.card_id is not None
        for pair, b in self.monitor_btns.items():
            on = self.state["escucha_directa"][pair]
            b.setChecked(on)
            b.setText("Activada" if on else "Apagada")
            b.setEnabled(ok)
        for mode, b in self.mode_btns.items():
            b.setChecked(self.state["modo"] == mode)
            b.setEnabled(ok)
        self.level.setValue(self.state["nivel_software"])
        self.level_value.setText(fader_text(self.state["nivel_software"]))
        self.level.setEnabled(ok and self._software())
        self.monitor_note.setText(
            "Por PipeWire: con nivel propio,\nunos 10-15 ms de retardo." if self._software()
            else "Por dentro de la tarjeta: sin retardo.\nNivel fijo (lo marca la ganancia).")
        self._applying = False

    def apply_monitor_state(self, restart: bool = False) -> None:
        """Pone en la tarjeta lo que el panel recuerda (al abrir, reconectar o cambiar).

        El orden evita oír la entrada dos veces: al pasar a software se apaga
        primero el hardware, y al volver a hardware se para primero el software.
        """
        if not self.card_id:
            return
        sw = self._software()
        if not sw:
            self.apply_software(restart)
        for pair, on in self.state["escucha_directa"].items():
            device.set_direct_monitor(self.card_id, pair, on and not sw)
        if sw:
            self.apply_software(restart)

    def apply_software(self, restart: bool = False) -> None:
        """Arranca o para los pw-loopback según el modo y las parejas."""
        found = softmon.running()
        nodes = device.find_pw_nodes()
        stopped = False
        for pair, on in self.state["escucha_directa"].items():
            want = self._software() and on
            if pair in found and (not want or restart):
                softmon.stop(pair, found)
                found.pop(pair)
                stopped = True
            if want and pair not in found and nodes.source and nodes.sink:
                if stopped:
                    time.sleep(0.2)  # que el anterior suelte su nodo
                softmon.start(pair, nodes.source, nodes.sink)
                nid = softmon.wait_for(pair)
                if nid is not None:
                    found[pair] = (nid, None)
        self.sw_nodes = {p: nid for p, (nid, _pid) in found.items()}
        lin = fader_to_linear(self.state["nivel_software"])
        for nid in self.sw_nodes.values():
            softmon.set_level(nid, lin)

    def on_mode(self, mode: str) -> None:
        if self._applying or not self.card_id or mode == self.state["modo"]:
            self._sync_monitor_buttons()
            return
        self.state["modo"] = mode
        state.save(self.state)
        self.apply_monitor_state()
        self._sync_monitor_buttons()

    def on_monitor_toggled(self, pair: str, on: bool) -> None:
        if self._applying or not self.card_id:
            return
        self.state["escucha_directa"][pair] = on
        if self._software():
            self.apply_software()
        elif not device.set_direct_monitor(self.card_id, pair, on):
            self.state["escucha_directa"][pair] = not on
        state.save(self.state)
        self._sync_monitor_buttons()

    def on_level(self, v: int) -> None:
        self.level_value.setText(fader_text(v))
        if self._applying:
            return
        self.state["nivel_software"] = v
        lin = fader_to_linear(v)
        for nid in self.sw_nodes.values():
            softmon.set_level(nid, lin)
        if not self.level.isSliderDown():
            state.save(self.state)

    def freq_natural(self) -> int:
        """Ancho de «Frecuencia» con cada valor en una sola línea (según el texto
        que tenga ahora: al abrir aún están vacíos)."""
        g = self.g_rate
        keys = max(k.sizeHint().width() for k in g._keys)
        vals = max(lab.fontMetrics().horizontalAdvance(re.sub(r"<[^>]+>", "", lab.text()))
                   for lab in g._vals.values())
        return keys + g.horizontalSpacing() + vals + 32 + 4  # 32: márgenes del recuadro

    def place(self) -> None:
        """Coloca los recuadros (una vez) y ajusta el bloque: tres arriba y los dos
        mezcladores abajo. «Frecuencia» no se estrecha por debajo de su texto en una
        línea; si su texto crece, el bloque crece y se escala un poco más."""
        left, freq, esc, box_in, box_out = self._flow
        freq.setMinimumWidth(self.freq_natural())
        if not self._placed:
            self._placed = True
            g, m = self.info_grid, self.meter_grid
            g.addWidget(left, 0, 0)
            g.addWidget(freq, 0, 1)
            g.addWidget(esc, 0, 2)
            for i, k in enumerate((1, 2, 1)):
                g.setColumnStretch(i, k)
            m.addWidget(box_in, 0, 0)
            m.addWidget(box_out, 0, 1)
            m.setColumnStretch(0, 1)
            m.setColumnStretch(1, 1)
        self.view.set_block_size()

    # -- bandeja del sistema --
    def setup_tray(self) -> None:
        """Icono junto al reloj: cerrar la ventana la esconde ahí (sigue vigilando la
        tarjeta y reponiendo la escucha); clic la muestra; «Salir» cierra de verdad."""
        self._quitting = False
        self.tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(QApplication.instance().windowIcon(), self)
        self.tray.setToolTip("KA6 Control")
        menu = QMenu()
        menu.setStyleSheet(f"QMenu {{ background: {G2}; color: {TXT}; border: 1px solid {G0}; }}"
                           f"QMenu::item {{ padding: 6px 18px; }}"
                           f"QMenu::item:selected {{ background: {AZUL}; color: white; }}")
        self._tray_menu = menu  # que no lo recoja el recolector
        menu.addAction("Mostrar panel", self.show_from_tray)
        menu.addSeparator()
        menu.addAction("Salir", self.quit_app)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self.on_tray)
        self.tray.show()

    def on_tray(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            if self.isVisible() and not self.isMinimized():
                self.close()  # a la bandeja
            else:
                self.show_from_tray()

    def show_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit_app(self) -> None:
        self._quitting = True
        self.close()
        if self.tray:
            self.tray.hide()
        QApplication.instance().quit()

    def showEvent(self, ev) -> None:
        super().showEvent(ev)
        if getattr(self, "connected", False) and not self.readers:
            self.start_meters()

    def closeEvent(self, ev) -> None:
        self.state["ventana"] = [self.width(), self.height()]
        state.save(self.state)
        # escondida no hace falta leer niveles: los medidores se paran y vuelven al mostrarla
        self.stop_meters()
        if self.tray and not self._quitting:
            ev.ignore()
            self.hide()
            return
        super().closeEvent(ev)

    # -- estado --
    def refresh(self) -> None:
        s = device.snapshot()
        now_connected = s.card_id is not None
        if now_connected != self.connected:
            self.connected = now_connected
            self.card_id = s.card_id
            if now_connected:
                # al reconectar, los pw-loopback se quedan sin destino: rearrancarlos
                self.apply_monitor_state(restart=self._seen_card)
                self._seen_card = True
                self.find_volume_nodes()
                self.apply_mutes()
                if self.isVisible():
                    self.start_meters()
            else:
                self.stop_meters()
            self._sync_monitor_buttons()

        if not s.card_id:
            self.status.setText(f'<span style="color:{ROJO}">●</span> No conectada')
            return
        u = s.usb
        usb_txt = ""
        if u:
            usb_txt = (f" · USB {'2.0' if u.speed_mbps == '480' else u.speed_mbps + ' Mbit/s'}"
                       f" · bcdDevice {u.bcd_device}")
        self.status.setText(f'<span style="color:{VERDE}">●</span> Conectada{usb_txt}')

        # reloj
        src = CLOCK_NAMES.get(s.clock_source or "", s.clock_source or "—")
        self.g_clock.set("src", src)
        self.g_clock.set("int", dot(s.clock_valid.get("Internal Clock")))
        self.g_clock.set("spdif", dot(s.clock_valid.get("External Clock (S/PDIF)")))

        # frecuencia
        def hz(st: device.StreamState) -> str:
            if not st.running or st.momentary_hz is None:
                return f'<span style="color:{SUAVE}">parada</span>'
            return f"{es_num(st.momentary_hz)} Hz"
        self.g_rate.set("real", f"{hz(s.playback)}  /  {hz(s.capture)}")
        hw = s.hw
        if hw.rate:
            self.g_rate.set("hw", f"{khz(hw.rate)} · periodo {hw.period_size} "
                                  f"({es_num(hw.period_ms or 0, 1)} ms) · buffer {hw.buffer_size}")
        else:
            self.g_rate.set("hw", f'<span style="color:{SUAVE}">sin abrir</span>')
        pw = s.pw_clock
        try:
            rate = int(pw.get("clock.rate", "0"))
            q = int(pw.get("clock.quantum", "0"))
            fr = int(pw.get("clock.force-rate", "0"))
            fq = int(pw.get("clock.force-quantum", "0"))
            txt = f"{khz(rate)} · quantum {q} ({es_num(1000 * q / rate, 1)} ms)"
            forced = [x for x in (fr and f"frecuencia {khz(fr)}", fq and f"quantum {fq}") if x]
            if forced:
                txt += f' · <span style="color:{AMBAR}">forzado: {", ".join(forced)}</span>'
            self.g_rate.set("pw", txt)
        except (ValueError, ZeroDivisionError):
            self.g_rate.set("pw", "—")
        rates = s.playback.rates or s.capture.rates
        self.g_rate.set("rates", " · ".join(khz(r) for r in rates) or "—")
        self.place()  # los textos de «Frecuencia» cambian su ancho natural

        self.read_volumes()

        # cada 5 s: si PipeWire se ha reiniciado, los medidores mueren con él
        self._tick += 1
        self.read_sub_vol()
        if self._tick % 5 == 1:
            self.read_sub_cut()
        if self._tick % 5 == 0 and self.isVisible() and (
                not self.readers or any(not r.isRunning() for r in self.readers)):
            self.start_meters()

        # cada 5 s: si la escucha por software se ha caído (PipeWire reiniciado), volver a ponerla
        if self._software() and self._tick % 5 == 0:
            want = {p for p, on in self.state["escucha_directa"].items() if on}
            found = softmon.running()
            self.sw_nodes = {p: nid for p, (nid, _pid) in found.items()}
            if want - set(found):
                self.apply_software()

        # La escucha directa no se lee de ALSA (su caché miente, NOTAS.md):
        # los botones muestran lo que el panel puso.
