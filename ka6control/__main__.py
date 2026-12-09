"""python3 -m ka6control"""

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from .ui import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("KA6 Control")
    app.setDesktopFileName("ka6-control")
    app.setWindowIcon(QIcon(str(Path(__file__).with_name("icon.svg"))))
    w = MainWindow()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
