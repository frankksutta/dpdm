#!/usr/bin/env pythonw
# -*- coding: utf-8 -*-
r"""dpdm — DPD Manager.

An on-demand control panel for running the Digital Pāḷi Dictionary locally, so word
lookups work offline and fast. It manages the local DPD server (FastAPI on
127.0.0.1:8080) and its data. Built on the gui-starter template (ai_patch):
Sizegrip-on-root, background-threaded loading, theme toggle, font scaling, tooltips,
persisted window geometry.

dpdm lives in the DPD projects hub but MANAGES an install at DPD_HOME (default C:\dpd-db).
Needs a Python with psutil + tkinter — that install's uv venv — so under a plain Python it
re-execs into DPD_HOME\.venv. Just double-click dpdm.pyw. Headless: python dpdm.pyw --json.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

DPD_HOME = Path(os.environ.get("DPD_HOME", r"C:\dpd-db"))
SCRIPT_DIR = Path(__file__).resolve().parent   # dpdm's own folder (the hub) — for assets


def _reexec_in_venv() -> None:
    """Relaunch under the DPD venv's python if psutil is missing here. subprocess (not
    os.execv) because os.execv on Windows won't quote the space in the OneDrive path."""
    try:
        import psutil  # noqa: F401
        return
    except ModuleNotFoundError:
        pass
    if os.environ.get("DPDM_BOOTSTRAPPED") == "1":
        return
    want_console = "--json" in sys.argv
    exe = DPD_HOME / ".venv" / "Scripts" / ("python.exe" if want_console else "pythonw.exe")
    if not exe.exists():
        return
    env = {**os.environ, "DPDM_BOOTSTRAPPED": "1"}
    argv = [str(exe), os.path.abspath(__file__), *sys.argv[1:]]
    try:
        if want_console:
            sys.exit(subprocess.run(argv, env=env).returncode)
        subprocess.Popen(argv, env=env)
        sys.exit(0)
    except OSError:
        return


_reexec_in_venv()

import json
import socket
import sqlite3
import threading
import time
import urllib.request
import webbrowser
from datetime import datetime

try:
    import psutil
except ModuleNotFoundError:
    psutil = None


# ═══════════════════════════════════════════════════════════════════════════════
# CONSTANTS
# ═══════════════════════════════════════════════════════════════════════════════

APP_NAME = "dpdm — DPD Manager"
APP_VERSION = "1.0.0"
APP_SLUG = "dpdm"

REPO = DPD_HOME
PATHS = {
    "DPD data (dpd.db)": REPO / "dpd.db",
    "Audio index":       REPO / "audio" / "db" / "dpd_audio_index.tsv",
    "Python venv":       REPO / ".venv",
    "Server code":       REPO,
    "Git metadata":      REPO / ".git",
    "Logs":              REPO / "logs",
    "Built extension":   REPO / "exporter" / "wxt_extension" / ".output" / "chrome-mv3",
}
SERVER_HOST, SERVER_PORT = "127.0.0.1", 8080
WEB_FALLBACK = "https://dpdict.net"
RELEASES_API = "https://api.github.com/repos/digitalpalidictionary/dpd-db/releases/latest"
TYPICAL_SERVER_MB = 320
DPD_STORE_ID = "hcbcholkdooblegdipdaicdknhmbpbna"
_LA = Path(os.environ.get("LOCALAPPDATA", ""))
BROWSERS = {
    "Brave":  _LA / "BraveSoftware" / "Brave-Browser" / "User Data",
    "Chrome": _LA / "Google" / "Chrome" / "User Data",
    "Edge":   _LA / "Microsoft" / "Edge" / "User Data",
}
ABOUT_LINKS = [
    ("DPD extension — Chrome Web Store",
     "https://chromewebstore.google.com/detail/digital-p%C4%81%E1%B8%B7i-dictionary/" + DPD_STORE_ID),
    ("DPD extension — install guide", "https://digitalpalidictionary.github.io/install/browser_extension/"),
    ("DPD project source (GitHub)", "https://github.com/digitalpalidictionary/dpd-db"),
    ("DPD data releases", "https://github.com/digitalpalidictionary/dpd-db/releases"),
    ("DPD documentation", "https://digitalpalidictionary.github.io"),
    ("DPD website (online lookups)", "https://dpdict.net"),
    ("This local server (when running)", "http://127.0.0.1:8080"),
]
# Sites where DPD auto-activates — good places to try it out.
TEST_DRIVE_LINKS = [
    ("s.4nt.org — Suttas, Side by Side", "https://s.4nt.org"),
    ("SuttaCentral", "https://suttacentral.net"),
    ("Tipiṭaka.org", "https://tipitaka.org"),
    ("Digital Pāḷi Reader", "https://digitalpalireader.online"),
]
DPD_LOGO = SCRIPT_DIR / "dpd-logo-128.png"   # app/window icon — official DPD logo
S4NT_ICON = SCRIPT_DIR / "s4nt-32.png"       # 32x32 s.4nt.org logo for the About link
S4NT_URL = "https://s.4nt.org"

THEMES = {
    "dark":  {"bg": "#1e1e1e", "fg": "#d4d4d4", "card": "#252526", "entry_bg": "#2d2d2d",
              "btn_bg": "#3a3a3a", "btn_fg": "#ffffff", "console_bg": "#0f0f0f",
              "console_fg": "#d4d4d4", "status_bg": "#252526", "status_fg": "#cccccc",
              "link": "#6ba7ff", "ok": "#4cff4c", "warn": "#ffb454",
              "tab_bg": "#2a2a2a", "tab_fg": "#9a9a9a", "tab_sel_bg": "#4a4238", "tab_sel_fg": "#ffffff"},
    "light": {"bg": "#f3f3f3", "fg": "#111111", "card": "#ffffff", "entry_bg": "#ffffff",
              "btn_bg": "#e1e1e1", "btn_fg": "#000000", "console_bg": "#ffffff",
              "console_fg": "#111111", "status_bg": "#e0e0e0", "status_fg": "#333333",
              "link": "#1a5fb4", "ok": "#1a7f37", "warn": "#a15c00",
              "tab_bg": "#cfc8b8", "tab_fg": "#6b6b6b", "tab_sel_bg": "#ffffff", "tab_sel_fg": "#1a1612"},
}
BTN_COLORS = {
    "primary": {"bg": "#0e639c", "fg": "#ffffff", "active": "#1177bb"},
    "success": {"bg": "#1a6b2e", "fg": "#ffffff", "active": "#1e8038"},
    "warning": {"bg": "#7a5c00", "fg": "#ffffff", "active": "#9a7400"},
    "danger":  {"bg": "#7a1c1c", "fg": "#ffffff", "active": "#9e2020"},
}


# ═══════════════════════════════════════════════════════════════════════════════
# DATA COLLECTION  (headless-testable; also drives --json)
# ═══════════════════════════════════════════════════════════════════════════════

def _server_up() -> bool:
    try:
        with socket.create_connection((SERVER_HOST, SERVER_PORT), timeout=0.4):
            return True
    except OSError:
        return False


def _server_procs():
    if not psutil:
        return []
    out = []
    for p in psutil.process_iter(["pid", "cmdline"]):
        cl = " ".join(p.info.get("cmdline") or [])
        if "uvicorn" in cl and "webapp.main" in cl:
            out.append(p)
    return out


def _proc_private_mb(p) -> int:
    try:
        mi = p.memory_info()
        return round((getattr(mi, "private", None) or mi.rss) / 1048576)
    except Exception:
        return 0


def _local_data_version() -> str:
    db = PATHS["DPD data (dpd.db)"]
    if not db.exists():
        return "not present"
    try:
        con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=2)
        for key in ("dpd_release_version", "db_release", "release_version"):
            row = con.execute("select value from db_info where key=?", (key,)).fetchone()
            if row:
                con.close()
                return row[0]
        con.close()
    except sqlite3.Error as e:
        return f"unreadable ({e})"
    return "unknown"


def _code_version() -> str:
    try:
        r = subprocess.run(["git", "-C", str(REPO), "describe", "--tags", "--always"],
                           capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except Exception:
        pass
    return "unknown"


def _built_extension_version() -> str:
    try:
        mf = PATHS["Built extension"] / "manifest.json"
        return json.loads(mf.read_text(encoding="utf-8")).get("version", "unknown")
    except Exception:
        return "not built"


def _latest_release() -> dict:
    try:
        req = urllib.request.Request(RELEASES_API, headers={"User-Agent": "dpdm"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            d = json.load(resp)
        return {"tag": d.get("tag_name", "?"), "published": (d.get("published_at") or "")[:10]}
    except Exception as e:
        return {"error": str(e)}


def _profiles(user_data: Path):
    profs = []
    if not user_data.exists():
        return profs
    if (user_data / "Default").exists():
        profs.append(user_data / "Default")
    try:
        profs += [p for p in user_data.glob("Profile *") if p.is_dir()]
    except OSError:
        pass
    return profs


def detect_dpd_extensions() -> list:
    built_ver = _built_extension_version()
    results = []
    for bname, ud in BROWSERS.items():
        if not ud.exists():
            continue
        status = "not detected"
        for prof in _profiles(ud):
            try:
                edir = prof / "Extensions" / DPD_STORE_ID
                if edir.exists():
                    vers = sorted([d.name for d in edir.iterdir() if d.is_dir()])
                    status = f"installed from store ({vers[-1].split('_')[0] if vers else '?'})"
                    break
                hit = False
                for prefs in ("Secure Preferences", "Preferences"):
                    pf = prof / prefs
                    if not pf.exists():
                        continue
                    txt = pf.read_text(encoding="utf-8", errors="ignore").lower()
                    if "chrome-mv3" in txt and "wxt_extension" in txt:
                        status = f"loaded unpacked / dev build ({built_ver})"
                        hit = True
                        break
                    if DPD_STORE_ID in txt:
                        status = "installed from store"
                        hit = True
                        break
                if hit:
                    break
            except Exception:
                continue
        results.append({"browser": bname, "status": status})
    return results


def autoupdate_status() -> dict:
    db = PATHS["DPD data (dpd.db)"]
    mtime = None
    try:
        if db.exists():
            mtime = datetime.fromtimestamp(db.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    except OSError:
        pass
    state = {}
    try:
        state = json.loads((REPO / "dpdm_state.json").read_text(encoding="utf-8"))
    except Exception:
        pass
    return {"scheduled": bool(state.get("scheduled", False)),
            "interval": state.get("interval", "not scheduled"),
            "last_run": state.get("last_run", "never"),
            "data_file_mtime": mtime}


def _dir_size(path: Path) -> int:
    if not path.exists():
        return 0
    if path.is_file():
        try:
            return path.stat().st_size
        except OSError:
            return 0
    total = 0
    for root, _dirs, files in os.walk(path, onerror=lambda e: None):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def human(n) -> str:
    if n is None:
        return "n/a"
    f = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if f < 1024 or unit == "TB":
            return f"{f:.0f} {unit}" if unit in ("B", "KB") else f"{f:.2f} {unit}"
        f /= 1024
    return f"{f:.2f} TB"


def collect_status(with_disk: bool = True, with_source: bool = True) -> dict:
    up = _server_up()
    procs = _server_procs()
    server_mb = max((_proc_private_mb(p) for p in procs), default=0)
    server_pid = max(procs, key=_proc_private_mb).pid if procs else None
    if psutil:
        vm = psutil.virtual_memory()
        ram_total, ram_free = round(vm.total / 1048576), round(vm.available / 1048576)
    else:
        ram_total = ram_free = None
    local_ver = _local_data_version()
    latest = _latest_release() if with_source else {"pending": True}  # network — skip on fast path
    update_available = None
    if "tag" in latest and local_ver not in ("unknown", "not present"):
        update_available = (latest["tag"] != local_ver)
    disk, disk_total = {}, None
    if with_disk:
        db = _dir_size(PATHS["DPD data (dpd.db)"]); audio = _dir_size(PATHS["Audio index"])
        venv = _dir_size(PATHS["Python venv"]); git = _dir_size(PATHS["Git metadata"])
        logs = _dir_size(PATHS["Logs"]); ext = _dir_size(PATHS["Built extension"])
        repo_total = _dir_size(REPO)
        code_other = max(repo_total - (db + audio + venv + git + logs + ext), 0)
        disk = {"DPD data (dpd.db)": db, "Audio index": audio, "Python venv": venv,
                "Git metadata": git, "Built extension": ext, "Logs": logs,
                "Code (other files)": code_other}
        disk_total = repo_total
    return {
        "backend": f"LOCAL ({SERVER_HOST}:{SERVER_PORT})" if up else f"WEB ({WEB_FALLBACK})",
        "server_running": up, "server_pid": server_pid, "server_mem_mb": server_mb,
        "typical_server_mb": TYPICAL_SERVER_MB, "sys_ram_total_mb": ram_total,
        "sys_ram_free_mb": ram_free, "data_version_local": local_ver,
        "data_version_source": latest, "update_available": update_available,
        "code_version": _code_version(), "extension_built_version": _built_extension_version(),
        "extensions": detect_dpd_extensions(), "autoupdate": autoupdate_status(),
        "disk": disk, "disk_total": disk_total,
        "paths": {k: str(v) for k, v in PATHS.items()},
    }


def start_server() -> str:
    if _server_up():
        return "already running"
    (REPO / "logs").mkdir(exist_ok=True)
    logf = open(REPO / "logs" / "dpdm-uvicorn.log", "ab")
    flags = 0
    if os.name == "nt":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen(["uv", "run", "uvicorn", "exporter.webapp.main:app",
                      "--host", SERVER_HOST, "--port", str(SERVER_PORT)],
                     cwd=str(REPO), stdout=logf, stderr=logf, stdin=subprocess.DEVNULL,
                     creationflags=flags, close_fds=True)
    # wait briefly so the caller's refresh reflects the new state
    for _ in range(30):
        if _server_up():
            break
        time.sleep(0.3)
    return "server started" if _server_up() else "server starting (still preloading)…"


def stop_server() -> str:
    procs = _server_procs()
    if not procs:
        return "not running"
    for p in procs:
        try:
            for child in p.children(recursive=True):
                child.terminate()
            p.terminate()
        except Exception:
            pass
    if psutil:
        _gone, alive = psutil.wait_procs(procs, timeout=5)
        for p in alive:
            try:
                p.kill()
            except Exception:
                pass
    return "server stopped"


def _open_in_explorer(path: Path) -> None:
    try:
        if os.name == "nt":
            if path.exists() and path.is_file():
                subprocess.run(["explorer", "/select,", str(path)])
            else:
                os.startfile(str(path if path.exists() else path.parent))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.run(["open", str(path if path.exists() else path.parent)])
        else:
            subprocess.run(["xdg-open", str(path if path.exists() else path.parent)])
    except Exception:
        pass


def _fmt_main(s: dict) -> str:
    L = ["DPD — at a glance", ""]
    if s["server_running"]:
        L.append("Offline lookups   ●  ON — local server is serving lookups (no internet needed)")
    else:
        L.append("Offline lookups   ○  OFF — using the website dpdict.net (needs internet)")
    L.append("")
    if s["extensions"]:
        L.append("DPD browser ext   " + f"{s['extensions'][0]['browser']}: {s['extensions'][0]['status']}")
        for e in s["extensions"][1:]:
            L.append(" " * 18 + f"{e['browser']}: {e['status']}")
    else:
        L.append("DPD browser ext   no Chromium browser found")
    L.append("")
    src = s["data_version_source"]
    if "tag" in src:
        upd = "UPDATE AVAILABLE" if s["update_available"] else "up to date"
        L.append(f"Dictionary data   {s['data_version_local']}  (latest {src['tag']}, {src['published']}) — {upd}")
    elif src.get("pending"):
        L.append(f"Dictionary data   {s['data_version_local']}  (checking latest…)")
    else:
        L.append(f"Dictionary data   {s['data_version_local']}  (couldn't check source)")
    au = s["autoupdate"]
    if au["data_file_mtime"]:
        L.append(" " * 18 + f"local data file last changed: {au['data_file_mtime']}")
    L.append("")
    if au["scheduled"]:
        L.append(f"Auto-updates      scheduled: {au['interval']}; last run: {au['last_run']}")
    else:
        L.append("Auto-updates      not set up yet — updates are manual for now.")
    L.append("")
    if s["server_running"] and s["server_mem_mb"]:
        L.append(f"Memory            local server holds ~{s['server_mem_mb']} MB RAM (Stop to free it)")
    else:
        L.append(f"Memory            server stopped — ~{s['typical_server_mb']} MB when running")
    L.append("")
    L.append("Tip: the browser extension uses this local server automatically when it's running.")
    return "\n".join(L)


def _fmt_tech(s: dict) -> str:
    L = ["LOOKUPS",
         f"  Backend        : {s['backend']}",
         f"  Server         : {'running' if s['server_running'] else 'stopped'}"
         + (f"  (pid {s['server_pid']})" if s['server_pid'] else ""),
         "", "MEMORY",
         (f"  Local server   : ~{s['server_mem_mb']} MB held while running"
          if s['server_running'] and s['server_mem_mb']
          else f"  Local server   : 0 MB (stopped) — ~{s['typical_server_mb']} MB when running"),
         (f"  System RAM     : {s['sys_ram_free_mb']} MB free of {s['sys_ram_total_mb']} MB"
          if s['sys_ram_total_mb'] else "  System RAM     : n/a"),
         "", "VERSIONS & UPDATES",
         f"  DPD data (local)  : {s['data_version_local']}"]
    src = s["data_version_source"]
    if "tag" in src:
        L.append(f"  DPD data (source) : {src['tag']}  (released {src['published']})")
    elif src.get("pending"):
        L.append("  DPD data (source) : checking…")
    else:
        L.append(f"  DPD data (source) : could not check ({src.get('error', '?')})")
    if s["update_available"] is True:
        L.append("  >> UPDATE AVAILABLE — local data is behind the latest release.")
    elif s["update_available"] is False:
        L.append("  DPD data is up to date.")
    L += [f"  Server code       : {s['code_version']}",
          f"  Built extension   : {s['extension_built_version']}", "",
          "BROWSER EXTENSION (best-effort)"]
    for e in s["extensions"]:
        L.append(f"  {e['browser']:<16}: {e['status']}")
    L += ["", "DISK"]
    if s["disk"]:
        for label, size in s["disk"].items():
            L.append(f"  {label:<20}: {human(size)}")
        L.append(f"  {'TOTAL':<20}: {human(s['disk_total'])}")
    else:
        L.append("  (loading…)")
    L += ["", "LOCATIONS"]
    for label, path in s["paths"].items():
        L.append(f"  {label:<20}: {path}")
    return "\n".join(L)


# ═══════════════════════════════════════════════════════════════════════════════
# CONFIG  (JSON-backed settings — ~/.dpdm/config.json)
# ═══════════════════════════════════════════════════════════════════════════════

class Config:
    DEFAULTS = {"theme": "light", "font_size": 10, "window_geometry": "760x680"}

    def __init__(self):
        self._dir = Path.home() / f".{APP_SLUG}"
        self._file = self._dir / "config.json"
        self.data = self._load()

    def _load(self):
        try:
            if self._file.exists():
                return {**self.DEFAULTS, **json.loads(self._file.read_text("utf-8"))}
        except Exception:
            pass
        return self.DEFAULTS.copy()

    def save(self):
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
            self._file.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        except Exception:
            pass

    def get(self, k):
        return self.data.get(k, self.DEFAULTS.get(k))

    def set(self, k, v):
        self.data[k] = v
        self.save()


class Tooltip:
    _delay = 550

    def __init__(self, widget, text):
        self.widget, self.text = widget, text
        self._id = self._win = None
        widget.bind("<Enter>", self._schedule)
        widget.bind("<Leave>", self._cancel)
        widget.bind("<Button>", self._cancel)
        widget.bind("<Destroy>", self._cancel)

    def _schedule(self, _=None):
        self._cancel()
        self._id = self.widget.after(self._delay, self._show)

    def _cancel(self, _=None):
        if self._id:
            self.widget.after_cancel(self._id)
            self._id = None
        if self._win:
            self._win.destroy()
            self._win = None

    def _show(self):
        import tkinter as tk
        x = self.widget.winfo_rootx() + 18
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self._win = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        tk.Label(tw, text=self.text, justify="left", background="#ffffe0",
                 foreground="#000000", relief="solid", borderwidth=1,
                 font=("Segoe UI", 9), wraplength=360, padx=6, pady=4).pack()


# ═══════════════════════════════════════════════════════════════════════════════
# APP
# ═══════════════════════════════════════════════════════════════════════════════

class App:
    def __init__(self, root):
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.ttk = tk, ttk
        self.root = root
        self.cfg = Config()
        self.theme_name = self.cfg.get("theme")
        self.font_size = self.cfg.get("font_size")
        self.status = None
        self._loading = False
        self.link_labels = []
        self.CHROME = ("Segoe UI", 10)   # fixed chrome font — never scales with A+/A−

        root.title(f"{APP_NAME}  v{APP_VERSION}")
        root.geometry(self.cfg.get("window_geometry"))
        root.minsize(560, 480)
        root.protocol("WM_DELETE_WINDOW", self._on_close)
        try:  # app/window icon = official DPD logo
            self._icon = self.tk.PhotoImage(file=str(DPD_LOGO))
            root.iconphoto(True, self._icon)
        except Exception:
            self._icon = None
        try:  # 32x32 s.4nt.org logo for the featured link on the About tab
            self._s4nt_icon = self.tk.PhotoImage(file=str(S4NT_ICON))
        except Exception:
            self._s4nt_icon = None

        self.style = ttk.Style()
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass

        self._build_ui()
        self._apply_theme()
        self._apply_font()
        self._start_clock()
        # Instant first paint from a fast, local-only scan (no disk walk, no network),
        # then a full refresh in the background fills in "update available" + disk sizes.
        try:
            self._render(collect_status(with_disk=False, with_source=False))
        except Exception:
            pass
        self.refresh()

    # ── UI ──────────────────────────────────────────────────────────────────
    def _build_ui(self):
        tk, ttk = self.tk, self.ttk

        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        fm = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=fm)
        fm.add_command(label="Refresh   F5", command=self.refresh)
        fm.add_command(label="Clear console", command=lambda: self._clear_console())
        fm.add_separator()
        fm.add_command(label="Exit", command=self._on_close)
        hm = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=hm)
        hm.add_command(label="About", command=self._about)

        # Sizegrip pinned to the window's SE corner via place(). Keep a ref and lift() it
        # at the end of build so the (later-packed) status bar can't stack on top and hide it.
        self._grip = ttk.Sizegrip(self.root)
        self._grip.place(relx=1.0, rely=1.0, anchor="se")

        # Status bar + clock (BOTTOM first so it's never pushed off-screen).
        self._status_bar = tk.Frame(self.root, relief="sunken", bd=1)
        self._status_bar.pack(side="bottom", fill="x")
        self.status_var = tk.StringVar(value="Starting…")
        tk.Label(self._status_bar, textvariable=self.status_var, anchor="w",
                 padx=6).pack(side="left", fill="x", expand=True)
        self.clock_var = tk.StringVar(value="")
        tk.Label(self._status_bar, textvariable=self.clock_var, anchor="e",
                 font=("Consolas", 9)).pack(side="right", padx=(0, 20))

        self._progress = ttk.Progressbar(self.root, orient="horizontal", mode="indeterminate")
        self._progress.pack(side="bottom", fill="x")

        # Toolbar (TOP): appearance controls.
        tb = tk.Frame(self.root)
        tb.pack(side="top", fill="x", padx=8, pady=(8, 2))
        self.theme_btn = tk.Button(tb, text="☀", width=3, font=self.CHROME, command=self._toggle_theme)
        self.theme_btn.pack(side="left", padx=(0, 4))
        Tooltip(self.theme_btn, "Toggle dark / light appearance.")
        b = tk.Button(tb, text="A+", width=3, font=self.CHROME, command=lambda: self._change_font(+1)); b.pack(side="left", padx=2)
        Tooltip(b, "Bigger reading text (the tab & console text only — buttons stay put).")
        b = tk.Button(tb, text="A−", width=3, font=self.CHROME, command=lambda: self._change_font(-1)); b.pack(side="left", padx=2)
        Tooltip(b, "Smaller reading text.")
        b = tk.Button(tb, text="About", font=self.CHROME, command=self._about); b.pack(side="right")
        Tooltip(b, "Open the About tab — version and useful links.")

        # Server control buttons (colored so they don't blend in).
        content = tk.Frame(self.root)
        content.pack(fill="both", expand=True, padx=8, pady=4)
        ctrl = tk.Frame(content)
        ctrl.pack(fill="x", pady=(0, 6))

        def cbtn(parent, text, kind, cmd, tip):
            c = BTN_COLORS[kind]
            btn = tk.Button(parent, text=text, height=1, font=self.CHROME, bg=c["bg"], fg=c["fg"],
                            activebackground=c["active"], command=cmd)
            btn.pack(side="left", fill="x", expand=True, padx=(0, 4))
            Tooltip(btn, tip)
            return btn

        self.start_btn = cbtn(ctrl, "▶ Start", "success", lambda: self._action("Start server", start_server),
                              "Start the local DPD server for fast, offline lookups (preloads a few seconds).")
        self.stop_btn = cbtn(ctrl, "■ Stop", "danger", lambda: self._action("Stop server", stop_server),
                             "Stop the local server and free its ~320 MB RAM; lookups then use the website.")
        self.restart_btn = cbtn(ctrl, "⟳ Restart", "warning",
                                lambda: self._action("Restart server", lambda: (stop_server(), start_server())[-1]),
                                "Restart the local server (e.g. after updating the data).")
        cbtn(ctrl, "↻ Refresh", "primary", lambda: self.refresh(),
             "Re-check status, versions, disk and memory (runs in the background).")
        cbtn(ctrl, "🗎 Server log", "primary", self._tail_server_log,
             "Show the last lines of the server log in the Console below.")
        cbtn(ctrl, "📂 Locations", "primary", self._open_locations,
             "Open any DPD file or folder in File Explorer.")

        # Vertical split: tabs (top) + console (bottom), with a draggable sash.
        self.paned = ttk.Panedwindow(content, orient="vertical")
        self.paned.pack(fill="both", expand=True)

        self.nb = ttk.Notebook(self.paned)
        self.main_txt = self._make_text_tab("  Main  ")
        self.tech_txt = self._make_text_tab("  Tech details  ")
        self._build_about_tab()
        self.paned.add(self.nb, weight=3)

        cframe = tk.LabelFrame(self.paned, text="Console")
        self.console = self._scrolled(cframe)
        self.console.pack(fill="both", expand=True, padx=2, pady=2)
        self.paned.add(cframe, weight=1)

        self.root.bind("<F5>", lambda _: self.refresh())
        self._log("dpdm ready — managing " + str(DPD_HOME))
        self._grip.lift()   # raise above the status bar so the corner grip is visible

    def _scrolled(self, parent):
        from tkinter import scrolledtext
        t = scrolledtext.ScrolledText(parent, wrap="word", font=("Consolas", self.font_size),
                                      relief="flat", padx=8, pady=6)
        t.configure(state="disabled")
        return t

    def _make_text_tab(self, title):
        frame = self.ttk.Frame(self.nb)
        self.nb.add(frame, text=title)
        t = self._scrolled(frame)
        t.pack(fill="both", expand=True)
        return t

    def _build_about_tab(self):
        tk, ttk = self.tk, self.ttk
        outer = ttk.Frame(self.nb)
        self.nb.add(outer, text="  About  ")
        self.about_frame = outer

        # Scrollable: Canvas + Scrollbar + inner Frame (so content scrolls when it/zoom
        # overflows the tab).
        canvas = tk.Canvas(outer, highlightthickness=0, bd=0)
        vsb = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        self._about_canvas = canvas
        inner = ttk.Frame(canvas)
        win = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win, width=e.width))
        canvas.bind("<Enter>", lambda _e: canvas.bind_all(
            "<MouseWheel>", lambda ev: canvas.yview_scroll(int(-ev.delta / 120), "units")))
        canvas.bind("<Leave>", lambda _e: canvas.unbind_all("<MouseWheel>"))

        def heading(text, top=14):
            ttk.Label(inner, text=text, font=("Segoe UI", 11, "bold")).pack(
                anchor="w", padx=14, pady=(top, 2))

        def add_link(label, url):
            # Resource column: normal chrome size (via TLabel style). Hyperlink column:
            # smaller + link colour, so it reads as secondary and doesn't dwarf the label.
            row = ttk.Frame(inner)
            row.pack(fill="x", padx=14, pady=1)
            ttk.Label(row, text=label, width=34, anchor="w").pack(side="left")
            lk = tk.Label(row, text=url, fg=THEMES[self.theme_name]["link"], cursor="hand2",
                          font=("Segoe UI", 9, "underline"))
            lk.pack(side="left")
            lk.bind("<Button-1>", lambda _e, u=url: webbrowser.open(u))
            self.link_labels.append(lk)

        ttk.Label(inner, text=f"{APP_NAME}   v{APP_VERSION}",
                  font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=14, pady=(12, 2))
        ttk.Label(inner, text="Run the Digital Pāḷi Dictionary locally for fast, offline "
                  "lookups.").pack(anchor="w", padx=14, pady=(0, 6))

        heading("Resources", top=8)
        for label, url in ABOUT_LINKS:
            add_link(label, url)

        heading("Great places to test drive DPD")
        # Featured: s.4nt.org with its icon, styled to stand out from the plain links.
        feat = ttk.Frame(inner)
        feat.pack(fill="x", padx=14, pady=(4, 6))
        if self._s4nt_icon is not None:
            ic = tk.Label(feat, image=self._s4nt_icon, cursor="hand2")
            ic.pack(side="left", padx=(0, 10))
            ic.bind("<Button-1>", lambda _e: webbrowser.open(S4NT_URL))
        s4 = tk.Label(feat, text="s.4nt.org — Suttas, Side by Side",
                      fg=THEMES[self.theme_name]["link"], cursor="hand2",
                      font=("Segoe UI", 12, "bold"))
        s4.pack(side="left")
        s4.bind("<Button-1>", lambda _e: webbrowser.open(S4NT_URL))
        self.link_labels.append(s4)
        for label, url in TEST_DRIVE_LINKS:
            if url != S4NT_URL:
                add_link(label, url)

        ttk.Label(inner, text="DPD is by Bodhirasa and contributors. dpdm is a companion "
                  "manager.").pack(anchor="w", padx=14, pady=(16, 12))

    # ── text helpers ──────────────────────────────────────────────────────────
    def _set_text(self, widget, text):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")

    def _log(self, msg):
        self.console.configure(state="normal")
        self.console.insert("end", datetime.now().strftime("%H:%M:%S  ") + str(msg) + "\n")
        self.console.see("end")
        self.console.configure(state="disabled")

    def _log_ts(self, msg):
        self.root.after(0, lambda: self._log(msg))

    def _clear_console(self):
        self.console.configure(state="normal")
        self.console.delete("1.0", "end")
        self.console.configure(state="disabled")

    # ── background refresh (keeps the UI responsive) ────────────────────────────
    def refresh(self):
        if self._loading:
            return
        self._loading = True
        self._progress.start(12)
        self.status_var.set("Gathering status…")
        threading.Thread(target=self._refresh_worker, daemon=True).start()

    def _refresh_worker(self):
        try:
            s = collect_status(with_disk=True)
            self.root.after(0, lambda: self._render(s))
        except Exception as e:
            self._log_ts(f"status error: {e}")
        finally:
            self.root.after(0, self._refresh_done)

    def _refresh_done(self):
        self._loading = False
        self._progress.stop()
        self.status_var.set("Ready")

    def _render(self, s):
        self.status = s
        self._set_text(self.main_txt, _fmt_main(s))
        self._set_text(self.tech_txt, _fmt_tech(s))

    # ── actions (run off the UI thread) ─────────────────────────────────────────
    def _action(self, label, fn):
        self._log(f"{label}…")
        self.status_var.set(f"{label}…")

        def worker():
            try:
                r = fn()
            except Exception as e:
                r = f"error: {e}"
            self._log_ts(f"{label}: {r}")
            self.root.after(300, self.refresh)

        threading.Thread(target=worker, daemon=True).start()

    def _tail_server_log(self):
        lf = REPO / "logs" / "dpdm-uvicorn.log"
        try:
            lines = lf.read_text(encoding="utf-8", errors="ignore").splitlines()[-40:]
            self._log(f"── {lf.name} (last {len(lines)} lines) ──")
            for line in lines:
                self._log(line)
        except OSError:
            self._log(f"no server log yet at {lf}")

    def _open_locations(self):
        tk, ttk = self.tk, self.ttk
        win = tk.Toplevel(self.root)
        win.title("Open location")
        win.configure(bg=THEMES[self.theme_name]["bg"])
        for label, path in PATHS.items():
            row = ttk.Frame(win)
            row.pack(fill="x", padx=8, pady=3)
            ttk.Label(row, text=label, width=20).pack(side="left")
            ttk.Button(row, text="Open", command=lambda p=path: _open_in_explorer(p)).pack(side="left")

    def _about(self):
        self.nb.select(self.about_frame)

    # ── clock ───────────────────────────────────────────────────────────────────
    def _start_clock(self):
        self._tick()

    def _tick(self):
        self.clock_var.set(datetime.now().strftime("%H:%M:%S"))
        self.root.after(1000, self._tick)

    # ── theme + font ────────────────────────────────────────────────────────────
    def _apply_theme(self):
        tk = self.tk
        t = THEMES[self.theme_name]
        self.style.configure(".", background=t["bg"], foreground=t["fg"])
        self.style.configure("TFrame", background=t["bg"])
        self.style.configure("TLabel", background=t["bg"], foreground=t["fg"], font=self.CHROME)
        self.style.configure("TButton", background=t["btn_bg"], foreground=t["btn_fg"], font=self.CHROME)
        self.style.configure("TNotebook", background=t["bg"], borderwidth=0, tabmargins=(4, 4, 4, 0))
        self.style.configure("TNotebook.Tab", background=t["tab_bg"], foreground=t["tab_fg"],
                             padding=(16, 7), font=self.CHROME)
        self.style.map("TNotebook.Tab",
                       background=[("selected", t["tab_sel_bg"])],
                       foreground=[("selected", t["tab_sel_fg"])],
                       expand=[("selected", (1, 2, 1, 0))])
        self.root.configure(bg=t["bg"])
        if getattr(self, "_about_canvas", None) is not None:
            self._about_canvas.configure(bg=t["bg"])
        for w in (self.main_txt, self.tech_txt, self.console):
            w.configure(bg=t["console_bg"], fg=t["console_fg"], insertbackground=t["console_fg"])
        self._status_bar.configure(bg=t["status_bg"])
        for ch in self._status_bar.winfo_children():
            try:
                ch.configure(bg=t["status_bg"], fg=t["status_fg"])
            except tk.TclError:
                pass
        self.theme_btn.config(text="☀" if self.theme_name == "dark" else "🌙")
        self._apply_theme_recursive(self.root, t)
        # link colours LAST: the recursive themer sets every Label fg to the normal
        # text colour, so restore the link colour afterwards or links look like plain text.
        for lk in self.link_labels:
            lk.configure(fg=t["link"])

    def _apply_theme_recursive(self, widget, t):
        tk = self.tk
        skip = (self.main_txt, self.tech_txt, self.console)
        if widget in skip:
            return
        try:
            cls = widget.winfo_class()
            if cls in ("Frame", "Labelframe", "Toplevel"):
                widget.configure(bg=t["bg"])
            elif cls == "Label":
                widget.configure(bg=t["bg"], fg=t["fg"])
            elif cls == "Button":
                if widget.cget("bg") not in {v["bg"] for v in BTN_COLORS.values()}:
                    widget.configure(bg=t["btn_bg"], fg=t["btn_fg"], activebackground=t["btn_bg"])
        except tk.TclError:
            pass
        for ch in widget.winfo_children():
            self._apply_theme_recursive(ch, t)

    def _toggle_theme(self):
        self.theme_name = "light" if self.theme_name == "dark" else "dark"
        self.cfg.set("theme", self.theme_name)
        self._apply_theme()

    def _apply_font(self):
        # A+/A− scales ONLY the reading text areas (Main / Tech / Console). All chrome —
        # buttons, tabs, About labels & links — uses fixed sizes so it never balloons.
        for w in (self.main_txt, self.tech_txt, self.console):
            w.configure(font=("Consolas", self.font_size))

    def _change_font(self, delta):
        self.font_size = max(7, min(24, self.font_size + delta))
        self.cfg.set("font_size", self.font_size)
        self._apply_font()

    def _on_close(self):
        try:
            self.cfg.set("window_geometry", self.root.geometry())
        except Exception:
            pass
        self.root.destroy()


def launch_gui():
    import tkinter as tk
    root = tk.Tk()
    try:
        App(root)
        root.mainloop()
    except BaseException as e:  # noqa: BLE001 — a .pyw has no console; log crashes
        try:
            (REPO / "logs").mkdir(exist_ok=True)
            import traceback
            (REPO / "logs" / "dpdm-error.log").write_text(
                "".join(traceback.format_exception(e)), encoding="utf-8")
        except Exception:
            pass
        raise


if __name__ == "__main__":
    if "--json" in sys.argv:
        print(json.dumps(collect_status(with_disk="--no-disk" not in sys.argv), indent=2))
    else:
        launch_gui()
