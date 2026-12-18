#!/usr/bin/env bash
rm -rf "$HOME/.local/share/swipe-switcher-beta" "$HOME/.local/share/applications/swipe-switcher-beta.desktop" \
       "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/swipe-switcher-beta.desktop"
echo "Swipe Switcher Beta removed. (Settings stay in ~/.config/swipe-switcher-beta; delete that folder too if you like.)"
