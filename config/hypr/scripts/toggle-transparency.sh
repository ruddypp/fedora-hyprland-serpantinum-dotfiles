#!/usr/bin/env bash
# Super+T: nyala/matikan transparan + blur di semua jendela aplikasi.
# Nilai saat nyala harus sama dengan decoration di config/settings.lua.
ON_ACTIVE=0.92
ON_INACTIVE=0.85
# blur: true = nyala, false = mati. Blur tipis: ubah size/passes di settings.lua
ON_BLUR=false
STATE="${XDG_RUNTIME_DIR:-/tmp}/hypr-transparency-off"

if [ -f "$STATE" ]; then
    rm -f "$STATE"
    hyprctl eval "hl.config({ decoration = { active_opacity = $ON_ACTIVE, inactive_opacity = $ON_INACTIVE, blur = { enabled = $ON_BLUR } } })" >/dev/null
    notify-send -a "Hyprland" -t 1500 "Transparan: nyala"
else
    touch "$STATE"
    hyprctl eval "hl.config({ decoration = { active_opacity = 1.0, inactive_opacity = 1.0, blur = { enabled = false } } })" >/dev/null
    notify-send -a "Hyprland" -t 1500 "Transparan: mati"
fi
