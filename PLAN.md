# dpdm — “DPD Local” one-click app + auto-update: plan

**For: Bodhirasa (DPD).** A proposal to turn the *local DPD server you already maintain*
into a one-click, self-updating desktop app for ordinary readers — Windows and Linux
first, macOS later — so anyone can have fully-offline, fast DPD lookups without touching
Python, `uv`, or a terminal.

---

## The goal in one line

**Download → run → done.** The app installs everything the local DPD webserver needs,
runs it on `127.0.0.1:8080`, and keeps both itself and the DPD data up to date
automatically (DPD ships new data ~monthly). The DPD browser extension then uses that
local server automatically, so lookups work offline and fast.

---

## What already works (proven on Windows this week)

- **Your webapp is the engine.** `exporter/webapp/main.py` (FastAPI + uvicorn) runs
  locally against `dpd.db` and serves `/search_json` fully offline — verified end to end.
- **Zero-config for the extension.** The extension’s `getApiBaseUrl()` already auto-detects
  a local server on `127.0.0.1:8080` and routes to it, falling back to `dpdict.net` when
  it’s absent. So “install the local app” instantly makes the extension offline-capable.
- **Ecosystem bits already merged upstream:** `s.4nt.org` in `AUTO_DOMAINS` (#256), the
  `data-dpd` self-announce marker (#258), and the popout state-integrity fixes (#257).
- **dpdm GUI exists and runs.** A small Tkinter manager (this repo) that shows: local-vs-web
  status, DPD-data version vs. latest at source (update available?), server RAM (~320 MB),
  disk usage, exact file locations, per-browser extension detection, start/stop/restart,
  a console + server-log tail, light/dark theme, and an About tab with links.

The missing piece is **packaging + auto-update** so non-technical users can run it.

---

## The distribution problem (why it isn’t already trivial)

The webapp isn’t a standalone binary — it needs Python + `uv` + the repo code + `dpd.db`
(~2 GB expanded / ~177 MB compressed) + the audio-index TSV. A casual reader can’t set that
up. So the app has to do it for them, invisibly, and keep it current.

Note (scope-reducing): for the **extension’s** `/search_json`, only `dpd.db` + the audio
index TSV are needed — the search-index build is only for the webapp’s own search page and
can be skipped for a lookup-only install.

---

## Proposed architecture — dpdm = installer + supervisor + updater

One small app, three jobs:

1. **Installer (first run).** Into a per-user data dir (`%LOCALAPPDATA%\dpd-local` /
   `~/.local/share/dpd-local`): fetch the webapp code (a release **zip**, not a git clone),
   ensure a Python runtime + deps via **`uv`** (a single self-contained binary that can also
   install Python — no system Python required), then download `dpd.db` + the audio index
   with a progress screen. No dev tools, no terminal.
2. **Supervisor.** Start/stop the local `uvicorn` server; optionally launch on login; show
   live status (this is today’s dpdm GUI).
3. **Updater.** On a schedule, run *your existing* `server-update` recipe — pull latest code,
   `uv sync`, download the latest `dpd.db` from `releases/latest`, refresh the audio index,
   restart. **This is your logic; we just automate it on the user’s machine.**

---

## Auto-update design — solving what GoldenDict couldn’t

Two **decoupled** update streams:

- **DPD data (the frequent one):** driven by a version pointer (GitHub `releases/latest`, or
  a tiny hosted `version.json`). Download → **checksum-verify** → **atomic swap** of `dpd.db`
  → restart. No reinstall — exactly the piece GoldenDict couldn’t do.
- **App binary (rare):** a signed auto-updater with a versioned manifest.

Check weekly; DPD releases ~monthly.

---

## Packaging (cross-platform exe)

- **Recommended:** ship a small **PyInstaller** binary of dpdm (Windows `.exe`, Linux
  binary / **AppImage**). Heavy assets (`dpd.db`, deps) are fetched on first run into the
  data dir, so the download stays small and the app self-heals on update.
- **Alternative:** Docker + Watchtower — rock-solid hands-off updates, but Docker Desktop is
  a heavy dependency for casual users. Good as a “power option,” not the default.

---

## What we’d want from you (Bodhirasa)

1. **Blessing** to package the webapp as an end-user “DPD Local” app (or to fold dpdm into
   `dpd-db` as an official companion).
2. **Confirm the minimal runtime set** for a lookup-only install (we believe: `dpd.db` +
   audio-index TSV; search index optional).
3. Ideally, a **canonical “latest data” pointer** — `releases/latest` already works; a small
   `version.json` would be even cleaner.
4. A view on **code-signing** (Windows Authenticode, macOS notarization) for warning-free
   installs — or we ship unsigned first and accept the OS warnings.

---

## Phased delivery

| Phase | Deliverable |
|------|-------------|
| 1 | **Windows MVP** — dpdm `.exe`: installs `uv`+code+data, runs the server, GUI status, manual **Update now**. |
| 2 | **Auto-update** — scheduled data refresh (checksum + atomic swap) + app self-update. |
| 3 | **Linux** (AppImage), then **macOS**. |
| 4 | Polish — signing, delta data updates, “stop server when idle”. |

---

## Status

- dpdm GUI + status/data layer: **done, running.**
- Local-server-offline proof on Windows: **done.**
- Next: the installer/bootstrap + the data auto-updater (Phase 1 → 2).

*dpdm is a community companion; DPD itself is by Bodhirasa and contributors.*
