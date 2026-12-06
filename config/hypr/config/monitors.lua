-- Derived from Serpantinum (https://github.com/ilyamiro/serpantinum), AGPL-3.0.
-- Modified by fedora-hyprland-serpantinum-dotfiles.
hl.monitor({
  output = "",
  mode = "preferred",
  position = "auto",
  scale = 1.2,
})

-- Layar laptop: kiri, scale 1.2 (jangan diubah)
hl.monitor({
  output = "eDP-1",
  mode = "1920x1080@60",
  position = "0x0",
  scale = 1.2,
})

-- HDMI (TV/monitor eksternal): mirror layar laptop 1:1. Mode bawaan TV LG cuma 1360x768, jadi paksa 1080p
hl.monitor({
  output = "HDMI-A-1",
  mode = "1920x1080@60",
  position = "auto",
  scale = 1.2,
  mirror = "eDP-1",
})
