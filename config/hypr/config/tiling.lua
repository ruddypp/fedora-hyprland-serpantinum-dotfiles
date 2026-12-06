-- Tiling dwindle yang natural: jendela baru selalu muncul di kanan/bawah,
-- split tidak lompat-lompat waktu resize, dan dialog/popup tidak ikut di-tile.
hl.config({
  dwindle = {
    preserve_split = true,   -- arah split tetap setelah jendela ditutup/diresize
    force_split = 2,         -- jendela baru selalu di kanan/bawah (bukan ikut posisi mouse)
    smart_resizing = true,
    split_width_multiplier = 1.2, -- layar lebar: lebih cenderung split kiri-kanan
  },
  binds = {
    movefocus_cycles_fullscreen = false,
  },
  gestures = {
    workspace_swipe_use_r = true, -- swipe 3 jari urut 1-2-3-4-5, workspace kosong tidak dilewati
  },
})

-- App (Chrome dkk.) minta maximize sendiri -> bikin tiling kacau. Abaikan.
hl.window_rule({
  name = "suppress-maximize-events",
  match = { class = ".*" },
  suppress_event = "maximize",
})

-- Jendela XWayland kosong (drag handle/tooltip) jangan curi fokus
hl.window_rule({
  name = "fix-xwayland-drags",
  match = { class = "^$", title = "^$", xwayland = true, float = true, fullscreen = false, pin = false },
  no_focus = true,
})

-- Dialog & utilitas kecil: float di tengah, jangan dipaksa tile
hl.window_rule({
  name = "float-dialogs",
  match = { title = "^(Open File|Open Folder|Save File|Save As|Select a File|Choose Files|File Upload|Open|Save|Rename.*|Properties|.* Properties|Confirm.*|Authentication Required)$" },
  float = true,
  center = true,
})

hl.window_rule({
  name = "float-portal-picker",
  match = { class = "^(xdg-desktop-portal-gtk|xdg-desktop-portal-gnome|org.freedesktop.impl.portal.desktop.*)$" },
  float = true,
  center = true,
})

hl.window_rule({
  name = "float-utilities",
  match = { class = "^(pavucontrol|org.pulseaudio.pavucontrol|nm-connection-editor|blueman-manager|.blueman-manager-wrapped|hyprland-share-picker|hyprland-dialog|hyprland-donate-screen|polkit-gnome-authentication-agent-1|org.gnome.Calculator|satty)$" },
  float = true,
  center = true,
})

-- Picture-in-Picture Chrome/Firefox: melayang, nempel di semua workspace
hl.window_rule({
  name = "pip",
  match = { title = "^(Picture.in.[Pp]icture)$" },
  float = true,
  pin = true,
  keep_aspect_ratio = true,
})
