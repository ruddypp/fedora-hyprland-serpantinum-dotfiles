-- Derived from Serpantinum (https://github.com/ilyamiro/serpantinum), AGPL-3.0.
-- Modified by fedora-hyprland-serpantinum-dotfiles.
hl.env("XDG_CURRENT_DESKTOP", "Hyprland")
hl.env("XDG_SESSION_TYPE", "wayland")
hl.env("XDG_SESSION_DESKTOP", "Hyprland")
-- ~/.local/bin (satty, wl-gammarelay-rs dari cargo) tidak ada di PATH sesi dari GDM
hl.env("PATH", os.getenv("HOME") .. "/.local/bin:" .. (os.getenv("PATH") or "/usr/local/bin:/usr/bin"))
-- Tema ikon dock/launcher Serpantinum (Quickshell)
hl.env("QS_ICON_THEME", "WhiteSur-dark")
