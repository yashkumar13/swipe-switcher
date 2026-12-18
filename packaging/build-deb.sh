#!/usr/bin/env bash
# Builds swipe-switcher-beta_<version>_amd64.deb from dist/SwipeSwitcherBeta (run after pyinstaller).
# Installs to /opt/swipe-switcher-beta, adds the app to the menu and sets up key access for Wayland.
set -e
cd "$(dirname "$0")/.."
VERSION=$(python3 -c "import re;print(re.search(r'__version__ = \"(.+?)\"', open('swipe_switcher/__init__.py').read())[1])")
ROOT=$(mktemp -d)
mkdir -p "$ROOT/DEBIAN" "$ROOT/opt/swipe-switcher-beta" "$ROOT/usr/bin" "$ROOT/usr/share/applications" \
         "$ROOT/usr/share/icons/hicolor/256x256/apps" "$ROOT/usr/lib/udev/rules.d" "$ROOT/usr/lib/modules-load.d"
cp -r dist/SwipeSwitcherBeta/. "$ROOT/opt/swipe-switcher-beta/"
ln -s /opt/swipe-switcher-beta/SwipeSwitcherBeta "$ROOT/usr/bin/swipe-switcher-beta"
cp swipe_switcher/assets/icon.png "$ROOT/usr/share/icons/hicolor/256x256/apps/swipe-switcher-beta.png"
cat > "$ROOT/usr/share/applications/swipe-switcher-beta.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Swipe Switcher Beta
Comment=Control windows with hand gestures
Exec=/opt/swipe-switcher-beta/SwipeSwitcherBeta
Icon=swipe-switcher-beta
Categories=Utility;
Terminal=false
StartupWMClass=SwipeSwitcherBeta
DESK
# Wayland: the logged-in user may use the virtual keyboard device (no groups, no re-login)
echo 'KERNEL=="uinput", SUBSYSTEM=="misc", TAG+="uaccess", OPTIONS+="static_node=uinput"' \
  > "$ROOT/usr/lib/udev/rules.d/70-swipe-switcher-beta-uinput.rules"
echo uinput > "$ROOT/usr/lib/modules-load.d/swipe-switcher-beta-uinput.conf"
SIZE=$(du -sk "$ROOT" | cut -f1)
cat > "$ROOT/DEBIAN/control" <<CTRL
Package: swipe-switcher-beta
Version: $VERSION
Section: utils
Priority: optional
Architecture: amd64
Maintainer: yashkumar13 <yashkumar13@users.noreply.github.com>
Installed-Size: $SIZE
Depends: wmctrl
Recommends: libxcb-cursor0
Homepage: https://github.com/yashkumar13/swipe-switcher
Description: Switch windows, tabs and apps with hand gestures
 Watches your webcam for hand gestures: swipe to switch windows (Alt+Tab),
 minimise everything, flip browser tabs or bring VS Code / Chrome / Brave forward.
CTRL
cat > "$ROOT/DEBIAN/postinst" <<'POST'
#!/bin/sh
set -e
modprobe uinput 2>/dev/null || true
udevadm control --reload-rules 2>/dev/null || true
udevadm trigger --name-match=uinput 2>/dev/null || true
update-desktop-database -q /usr/share/applications 2>/dev/null || true
gtk-update-icon-cache -q /usr/share/icons/hicolor 2>/dev/null || true
exit 0
POST
cat > "$ROOT/DEBIAN/postrm" <<'POST'
#!/bin/sh
udevadm control --reload-rules 2>/dev/null || true
update-desktop-database -q /usr/share/applications 2>/dev/null || true
exit 0
POST
chmod 755 "$ROOT/DEBIAN/postinst" "$ROOT/DEBIAN/postrm"
OUT="swipe-switcher-beta_${VERSION}_amd64.deb"
dpkg-deb --root-owner-group -Zxz --build "$ROOT" "$OUT" >/dev/null
rm -rf "$ROOT"
echo "$OUT"
