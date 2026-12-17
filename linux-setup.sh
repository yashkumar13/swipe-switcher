#!/usr/bin/env bash
# One-time setup for Linux on Wayland: let your user create a virtual keyboard (/dev/uinput).
# Run:  sudo ./linux-setup.sh
set -e
U="${SUDO_USER:-$USER}"
modprobe uinput
echo uinput > /etc/modules-load.d/swipe-switcher-uinput.conf
# permanent: the input group may use /dev/uinput (applies from the next login / reboot)
echo 'KERNEL=="uinput", SUBSYSTEM=="misc", GROUP="input", MODE="0660", OPTIONS+="static_node=uinput"' \
  > /etc/udev/rules.d/99-swipe-switcher-uinput.rules
usermod -aG input "$U"
udevadm control --reload-rules
udevadm trigger --name-match=uinput || true
# right now, without logging out: give this user access until the next reboot
setfacl -m "u:$U:rw" /dev/uinput 2>/dev/null || chmod 0666 /dev/uinput
ls -l /dev/uinput
echo "Done. You can run it now: python -m swipe_switcher --show"
