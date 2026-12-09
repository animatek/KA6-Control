"""python3 -m ka6control"""

import os
import sys

from PySide6.QtWidgets import QApplication

from . import state
from .ui import MainWindow


def main() -> int:
    # el zoom del panel es el factor de escala de Qt: escala letra, medidores y
    # márgenes por igual. Si ya viene QT_SCALE_FACTOR de fuera, manda ese.
    os.environ.setdefault("QT_SCALE_FACTOR", f"{state.load()['zoom']:.2f}")
    app = QApplication(sys.argv)
    app.setApplicationName("KA6 Control")
    app.setDesktopFileName("ka6-control")
    w = MainWindow()
    w.show()
    rc = app.exec()
    if w.restart_requested:
        # cambio de zoom: la ventana ya se cerró limpia (medidores parados);
        # se vuelve a abrir con el factor nuevo
        os.environ.pop("QT_SCALE_FACTOR", None)
        os.execv(sys.executable, [sys.executable, "-m", "ka6control", *sys.argv[1:]])
    return rc


if __name__ == "__main__":
    sys.exit(main())
