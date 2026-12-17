#!/usr/bin/env bash
rm -rf "$HOME/.local/share/swipe-switcher" "$HOME/.local/share/applications/swipe-switcher.desktop" \
       "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/swipe-switcher.desktop"
echo "Swipe Switcher removed. (Settings stay in ~/.config/swipe-switcher; delete that folder too if you like.)"
