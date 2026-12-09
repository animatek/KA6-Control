"""python3 -m ka6control"""

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from .ui import MainWindow

# un solo panel: si ya hay uno (quizá escondido en la bandeja), se le pide que se
# muestre y este se cierra
SOCKET = "ka6-control"


def already_running() -> bool:
    s = QLocalSocket()
    s.connectToServer(SOCKET)
    if s.waitForConnected(300):
        s.write(b"mostrar")
        s.waitForBytesWritten(300)
        s.disconnectFromServer()
        return True
    return False


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("KA6 Control")
    app.setDesktopFileName("ka6-control")
    app.setWindowIcon(QIcon(str(Path(__file__).with_name("icon.svg"))))
    if already_running():
        return 0
    w = MainWindow()
    # con icono en la bandeja, cerrar la ventana no cierra el programa
    app.setQuitOnLastWindowClosed(w.tray is None)
    QLocalServer.removeServer(SOCKET)  # por si quedó uno de un cierre brusco
    server = QLocalServer()
    server.listen(SOCKET)
    server.newConnection.connect(lambda: (server.nextPendingConnection(), w.show_from_tray()))
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
