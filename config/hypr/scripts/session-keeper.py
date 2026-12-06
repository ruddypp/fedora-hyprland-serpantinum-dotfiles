#!/usr/bin/env python3
"""Simpan daftar jendela Hyprland tiap menit, lalu buka lagi setelah login.

Dipakai supaya habis reboot (misal pindah ke Windows lalu balik) jendela kerja
muncul lagi di workspace yang sama:
  - Ghostty yang menjalankan Claude Code -> `claude --resume <sessionId>` di cwd-nya
  - Ghostty biasa -> dibuka lagi di cwd shell-nya
  - Chrome -> --restore-last-session (tab dipulihkan Chrome sendiri)
  - VS Code -> `code` (VS Code memulihkan jendelanya sendiri), lalu ditata per workspace
  - LibreOffice -> file yang sedang dibuka
  - Nautilus -> folder yang namanya sama dengan judul jendela (tebakan)

Perintah:
  session-keeper.py daemon    dipanggil dari autostart Hyprland: restore lalu simpan tiap 60 detik
  session-keeper.py watch     simpan tiap 60 detik saja, tanpa restore
  session-keeper.py save      simpan sekarang
  session-keeper.py restore   buka lagi dari sesi sebelumnya (last.json)
  session-keeper.py show      lihat isi simpanan
State: ~/.local/state/hypr-session/{current,last}.json
Matikan restore otomatis: touch ~/.local/state/hypr-session/no-autorestore
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
STATE = os.path.join(HOME, ".local/state/hypr-session")
CURRENT = os.path.join(STATE, "current.json")
LAST = os.path.join(STATE, "last.json")
NO_AUTO = os.path.join(STATE, "no-autorestore")
CLAUDE = shutil.which("claude") or os.path.join(HOME, ".local/bin/claude")
INTERVAL = 60
SPINNER = re.compile(r"^[^\w(\[]+\s*")


def hyprctl_json(what):
    out = subprocess.run(["hyprctl", "-j", what], capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError("hyprctl gagal")
    return json.loads(out.stdout or "null")


def children(pid):
    # Lewat ppid, bukan /proc/<pid>/task/<pid>/children: Ghostty men-spawn shell
    # dari thread lain sehingga file children thread utama kosong.
    out = []
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            with open(f"/proc/{name}/stat") as f:
                ppid = int(f.read().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            continue
        if ppid == pid:
            out.append(int(name))
    return out


def descendants(pid):
    out = []
    for c in children(pid):
        out.append(c)
        out += descendants(c)
    return out


def comm(pid):
    try:
        with open(f"/proc/{pid}/comm") as f:
            return f.read().strip()
    except OSError:
        return ""


def cwd(pid):
    try:
        return os.readlink(f"/proc/{pid}/cwd")
    except OSError:
        return HOME


def session_title(sess):
    """Judul terbaru sesi Claude (custom-title dari /rename menang atas ai-title)."""
    slug = re.sub(r"[^A-Za-z0-9]", "-", sess.get("cwd", ""))
    path = os.path.join(HOME, ".claude/projects", slug, sess["sessionId"] + ".jsonl")
    title = None
    try:
        with open(path, errors="ignore") as f:
            for line in f:
                if '"custom-title"' in line or '"ai-title"' in line:
                    try:
                        d = json.loads(line)
                    except ValueError:
                        continue
                    title = d.get("customTitle") or d.get("aiTitle") or title
    except OSError:
        pass
    return title


def claude_sessions():
    """{shell_pid: {"sessionId", "cwd", "title"}} untuk tiap Claude Code yang jalan."""
    found = {}
    sess_dir = os.path.join(HOME, ".claude/sessions")
    for name in os.listdir(sess_dir) if os.path.isdir(sess_dir) else []:
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(sess_dir, name)) as f:
                s = json.load(f)
        except (OSError, ValueError):
            continue
        pid = s.get("pid")
        if not pid or s.get("kind") != "interactive" or comm(pid) != "claude":
            continue
        s["title"] = session_title(s)
        found[pid] = s
    return found


def open_files(pid):
    files = []
    try:
        for fd in os.listdir(f"/proc/{pid}/fd"):
            try:
                p = os.readlink(f"/proc/{pid}/fd/{fd}")
            except OSError:
                continue
            if (p.startswith(HOME + "/") and "/." not in p[len(HOME):]
                    and os.path.isfile(p) and p not in files):
                files.append(p)
    except OSError:
        pass
    return files


def clean(title):
    return SPINNER.sub("", title or "").strip()


def snapshot():
    clients = [c for c in hyprctl_json("clients") if c.get("mapped") and c["workspace"]["id"] > 0]
    sessions = claude_sessions()
    entries = []

    # Ghostty: satu proses untuk semua jendela, jadi jendela dicocokkan lewat judul.
    ghostty = [c for c in clients if c["class"] == "com.mitchellh.ghostty"]
    shells = []
    for gpid in {c["pid"] for c in ghostty}:
        for sh in children(gpid):
            claude = next((sessions[d] for d in descendants(sh) if d in sessions), None)
            shells.append({"pid": sh, "cwd": cwd(sh), "claude": claude})
    free = list(shells)

    def take(pred):
        for sh in free:
            if pred(sh):
                free.remove(sh)
                return sh
        return None

    pending = []
    for c in ghostty:
        t = clean(c["title"])
        sh = take(lambda s: s["claude"] and s["claude"]["title"] and s["claude"]["title"] == t)
        if sh:
            entries.append(entry_ghostty(c, sh))
        else:
            pending.append(c)
    for c in pending:
        t = clean(c["title"])
        sh = (take(lambda s: s["claude"] and not s["claude"]["title"] and t == "Claude Code")
              or take(lambda s: not s["claude"])
              or take(lambda s: True))
        entries.append(entry_ghostty(c, sh) if sh else
                       {"kind": "terminal", "cwd": HOME})
        entries[-1].update(ws=c["workspace"]["id"], title=c["title"], cls=c["class"])

    for c in clients:
        cls = c["class"]
        base = {"ws": c["workspace"]["id"], "title": c["title"], "cls": cls}
        if cls == "com.mitchellh.ghostty":
            continue
        if cls == "google-chrome":
            entries.append({**base, "kind": "chrome"})
        elif cls == "code":
            entries.append({**base, "kind": "code"})
        elif cls.startswith("libreoffice"):
            entries.append({**base, "kind": "libreoffice", "files": open_files(c["pid"])})
        elif cls == "org.gnome.Nautilus":
            entries.append({**base, "kind": "nautilus"})
        else:
            entries.append({**base, "kind": "other", "cmd": cmdline(c["pid"])})
    entries.sort(key=lambda e: e["ws"])
    return {"saved_at": time.strftime("%Y-%m-%d %H:%M:%S"), "windows": entries}


def entry_ghostty(c, sh):
    e = {"ws": c["workspace"]["id"], "title": c["title"], "cls": c["class"]}
    if sh["claude"]:
        e.update(kind="claude", cwd=sh["claude"]["cwd"], session=sh["claude"]["sessionId"])
    else:
        e.update(kind="terminal", cwd=sh["cwd"])
    return e


def cmdline(pid):
    try:
        with open(f"/proc/{pid}/cmdline") as f:
            return [a for a in f.read().split("\0") if a]
    except OSError:
        return []


def save():
    data = snapshot()
    os.makedirs(STATE, exist_ok=True)
    tmp = CURRENT + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, CURRENT)
    return data


# ---------- restore ----------

def lua_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def launch(cmd, ws):
    subprocess.run(["hyprctl", "eval",
                    f'hl.exec_cmd({lua_str(cmd)}, {{ workspace = "{ws} silent" }})'],
                   capture_output=True)


def move(address, ws):
    subprocess.run(["hyprctl", "eval",
                    f'hl.dispatch(hl.dsp.window.move({{ workspace = "{ws}", follow = false, '
                    f'window = "address:{address}" }}))'], capture_output=True)


def addresses(cls=None):
    try:
        return {c["address"]: c for c in hyprctl_json("clients")
                if cls is None or c["class"] == cls}
    except (RuntimeError, ValueError):
        return {}


def wait_new(before, count=1, cls=None, timeout=20):
    end = time.time() + timeout
    new = {}
    while time.time() < end:
        now = addresses(cls)
        new = {a: c for a, c in now.items() if a not in before}
        if len(new) >= count:
            break
        time.sleep(0.4)
    return new


def find_dir(name):
    """Tebak folder Nautilus dari judul jendela: folder terbaru dengan nama itu di bawah ~."""
    best, best_mtime = None, -1
    skip = {"node_modules", "vendor", ".git"}
    for root, dirs, _ in os.walk(HOME):
        depth = root[len(HOME):].count(os.sep)
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in skip] if depth < 5 else []
        if os.path.basename(root) == name:
            m = os.path.getmtime(root)
            if m > best_mtime:
                best, best_mtime = root, m
    return best or HOME


def notify(msg):
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "-a", "Session", "Sesi dipulihkan", msg], capture_output=True)


def restore(path=LAST):
    try:
        with open(path) as f:
            data = json.load(f)
    except (OSError, ValueError):
        print(f"tidak ada simpanan di {path}")
        return
    wins = sorted(data.get("windows", []), key=lambda e: e["ws"])
    done_multi = set()
    restored, skipped = 0, []
    for e in wins:
        kind, ws = e["kind"], e["ws"]
        q = shlex.quote
        if kind == "claude":
            inner = f"{q(CLAUDE)} --resume {q(e['session'])}; exec bash -i"
            cmd = f"ghostty --working-directory={q(e['cwd'])} -e bash -ic {q(inner)}"
        elif kind == "terminal":
            cmd = f"ghostty --working-directory={q(e['cwd'])}"
        elif kind in ("chrome", "code"):
            if kind in done_multi:
                continue
            done_multi.add(kind)
            same = [w for w in wins if w["kind"] == kind]
            cls = e["cls"]
            before = addresses(cls)
            launch("google-chrome --restore-last-session" if kind == "chrome" else "code", ws)
            new = wait_new(before, count=len(same), cls=cls, timeout=30)
            place(new, same)
            restored += len(new)
            continue
        elif kind == "libreoffice":
            if not e.get("files"):
                skipped.append(e["title"])
                continue
            cmd = "libreoffice " + " ".join(q(p) for p in e["files"])
        elif kind == "nautilus":
            name = clean(e["title"])
            cmd = f"nautilus --new-window {q(find_dir(name) if name else HOME)}"
        else:
            if not e.get("cmd"):
                skipped.append(e["title"])
                continue
            cmd = " ".join(q(a) for a in e["cmd"])
        before = addresses()
        launch(cmd, ws)
        if wait_new(before, timeout=15):
            restored += 1
        else:
            skipped.append(e["title"])
    msg = f"{restored} jendela dibuka lagi dari simpanan {data.get('saved_at', '?')}"
    if skipped:
        msg += "\nTidak terbuka: " + ", ".join(skipped)
    print(msg)
    notify(msg)


def place(new, saved):
    """Pindahkan jendela app multi-window (Chrome/VS Code) ke workspace asalnya, cocokkan lewat judul."""
    left = list(saved)
    for addr, c in new.items():
        title = c["title"]
        # VS Code: "... - <folder> - Visual Studio Code" -> cocokkan nama folder
        key = title.replace(" - Visual Studio Code", "").rsplit(" - ", 1)[-1]
        match = next((s for s in left if s["title"].rsplit(" - ", 1)[-1] == key), None)
        match = match or (left[0] if left else None)
        if match:
            left.remove(match)
            if c["workspace"]["id"] != match["ws"]:
                move(addr, match["ws"])


def daemon():
    os.makedirs(STATE, exist_ok=True)
    if os.path.exists(CURRENT):
        shutil.copy2(CURRENT, LAST)
    time.sleep(3)  # tunggu bar/shell selesai start
    if os.path.exists(LAST) and not os.path.exists(NO_AUTO):
        restore(LAST)
    watch()


def watch():
    while True:
        time.sleep(INTERVAL)
        try:
            # Saat shutdown jendela ditutup satu per satu; kalau jumlahnya berubah
            # dalam 2 detik, lewati supaya simpanan tidak ketimpa daftar setengah.
            a = len(hyprctl_json("clients"))
            time.sleep(2)
            if len(hyprctl_json("clients")) == a:
                save()
        except Exception:
            pass  # Hyprland sedang mati/keluar: jangan timpa simpanan


def show(path):
    with open(path) as f:
        data = json.load(f)
    print("disimpan:", data["saved_at"])
    for e in data["windows"]:
        extra = e.get("session") or e.get("cwd") or ", ".join(e.get("files", [])) or ""
        print(f"  ws{e['ws']:<2} {e['kind']:<11} {clean(e['title'])[:50]:<50} {extra}")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "show"
    if mode == "daemon":
        daemon()
    elif mode == "watch":
        watch()
    elif mode == "save":
        save()
        show(CURRENT)
    elif mode == "restore":
        restore(sys.argv[2] if len(sys.argv) > 2 else LAST)
    elif mode == "show":
        show(sys.argv[2] if len(sys.argv) > 2 else
             (CURRENT if os.path.exists(CURRENT) else LAST))
    else:
        print(__doc__)
