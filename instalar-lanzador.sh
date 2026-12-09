#!/bin/sh
# Instala el lanzador de KA6 Control en el menú de aplicaciones (y en el
# escritorio, si existe la carpeta). Se puede volver a ejecutar sin problema;
# si mueves el repo de sitio, vuelve a ejecutarlo.
set -e
REPO="$(dirname "$(readlink -f "$0")")"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
ICON_DIR="$DATA/icons/hicolor/scalable/apps"
APPS="$DATA/applications"
mkdir -p "$ICON_DIR" "$APPS"
cp "$REPO/ka6control/icon.svg" "$ICON_DIR/ka6-control.svg"
cat > "$APPS/ka6-control.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=KA6 Control
GenericName=Panel de la Komplete Audio 6
Comment=Medidores, volumen, escucha directa y subwoofer de la Komplete Audio 6
Exec="$REPO/ka6-control"
Icon=ka6-control
Terminal=false
Categories=AudioVideo;Audio;Mixer;
Keywords=audio;tarjeta;komplete;mixer;mezclador;
StartupWMClass=ka6-control
DESKTOP
chmod +x "$APPS/ka6-control.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database -q "$APPS" || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t "$DATA/icons/hicolor" 2>/dev/null || true

DESK="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
if [ -d "$DESK" ] && [ "$DESK" != "$HOME" ]; then
    cp "$APPS/ka6-control.desktop" "$DESK/ka6-control.desktop"
    chmod +x "$DESK/ka6-control.desktop"
    # KDE y GNOME piden marcarlo como de confianza para lanzarlo sin preguntar
    command -v gio >/dev/null && gio set "$DESK/ka6-control.desktop" metadata::trusted true 2>/dev/null || true
    echo "Lanzador en el menú y en $DESK"
else
    echo "Lanzador en el menú de aplicaciones"
fi
