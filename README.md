# dpdm — DPD Manager

A small desktop control panel for running the **Digital Pāḷi Dictionary** locally, so word
lookups work **offline and fast**. It manages the local DPD web server (the FastAPI app from
[`digitalpalidictionary/dpd-db`](https://github.com/digitalpalidictionary/dpd-db)) and its
data, and shows their status.

> Goal: turn the local DPD server into a **one-click, self-updating** app for ordinary
> readers (Windows/Linux/macOS). See **[PLAN.md](PLAN.md)** for the distribution proposal.

## What it shows / does

- **Local vs web** — whether lookups are served from this machine (`127.0.0.1:8080`) or the
  website. The DPD browser extension auto-detects and uses the local server when it’s up.
- **Versions & updates** — local DPD-data version vs. the latest released at source.
- **Memory / disk / locations** — the ~320 MB the server holds while running, disk usage
  breakdown, and exactly where everything lives.
- **Controls** — start / stop / restart the server, tail its log, open locations.
- Tabs: **Main**, **Tech details**, **About** (links + test-drive sites). Light/dark theme,
  A−/A+ text scaling, persisted window state.

## Run

dpdm lives in the DPD-projects hub and *manages* a DPD install at `DPD_HOME`
(default `C:\dpd-db`). It needs a Python with `psutil` + `tkinter` — i.e. that install’s
`uv` venv — and re-execs into it automatically.

```
python dpdm.pyw            # GUI (double-click on Windows)
python dpdm.pyw --json     # headless status (for scripting/testing)
```

Set `DPD_HOME` if your DPD install lives elsewhere.

## Status

GUI + status layer: working. Next up: the installer/bootstrap + data auto-updater
(see PLAN.md). Built on the `gui-starter` tkinter template.

*dpdm is a community companion; DPD itself is by Bodhirasa and contributors.*
