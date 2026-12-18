#!/usr/bin/env bash
# Swipe Switcher Beta for Linux: installs for your user only (no admin needed), adds it to your apps menu.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.local/share/swipe-switcher-beta"
echo "Installing Swipe Switcher Beta to $DEST ..."
rm -rf "$DEST"
mkdir -p "$DEST"
cp -r "$HERE/SwipeSwitcherBeta/." "$DEST/"
chmod +x "$DEST/SwipeSwitcherBeta"
mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/swipe-switcher-beta.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Swipe Switcher Beta
Comment=Control windows with hand gestures
Exec="$DEST/SwipeSwitcherBeta"
Icon=input-gaming
Categories=Utility;
Terminal=false
DESK
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
# Qt needs this one library, missing on some minimal installs
if ! ldconfig -p 2>/dev/null | grep -q libxcb-cursor.so.0 && [ "${XDG_SESSION_TYPE:-}" != "wayland" ]; then
  echo "Note: if the app doesn't open, run:  sudo apt install libxcb-cursor0"
fi
echo "Done. Open \"Swipe Switcher Beta\" from your apps menu."
