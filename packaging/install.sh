#!/usr/bin/env bash
# Swipe Switcher for Linux: installs for your user only (no admin needed), adds it to your apps menu.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.local/share/swipe-switcher"
echo "Installing Swipe Switcher to $DEST ..."
rm -rf "$DEST"
mkdir -p "$DEST"
cp -r "$HERE/SwipeSwitcher/." "$DEST/"
chmod +x "$DEST/SwipeSwitcher"
mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/swipe-switcher.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Swipe Switcher
Comment=Control windows with hand gestures
Exec="$DEST/SwipeSwitcher"
Icon=input-gaming
Categories=Utility;
Terminal=false
DESK
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
# Qt needs this one library, missing on some minimal installs
if ! ldconfig -p 2>/dev/null | grep -q libxcb-cursor.so.0 && [ "${XDG_SESSION_TYPE:-}" != "wayland" ]; then
  echo "Note: if the app doesn't open, run:  sudo apt install libxcb-cursor0"
fi
echo "Done. Open \"Swipe Switcher\" from your apps menu."
