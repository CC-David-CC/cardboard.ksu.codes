# Cardboard Studio

Cardboard Studio is a Linux-hosted workshop for designing layered cardboard
objects, inspecting them in 3D, and downloading actual-size fabrication plans.
The production hostname is **https://cardboard.ksu.codes**.

Python 3.11-3.13 / FastAPI / SQLite / ReportLab / plain JavaScript / locally
vendored Three.js. No Node runtime, Docker, cloud database or external AI service
is required. Assets and application functionality work without runtime internet.

## Production locations

Source: `dflanag3@box-git:/srv/data/git/cardboard.ksu.codes.git`, branch `main`.
Linux checkout: `/home/dflanag3/webhost-sites/sites/cardboard.ksu.codes`.
Active release: `/srv/webapps/cardboard.ksu.codes/current`.
Persistent SQLite and PNG cache: `/var/lib/cardboard-studio/`.
Service: `web-cardboard-ksu-codes.service`, backend `127.0.0.1:8019`.

See [deploy/STORAGE.md](deploy/STORAGE.md) for the complete storage map, backup
rules and managed deployment workflow. Git contains source and evidence; it does
not contain accounts, sessions or the live project database. Application updates
and rollbacks preserve the data directory. Caddy handles HTTPS and redirects;
only public ports 80/443 are used.

## Linux development and validation

Use a fresh Linux virtual environment, not a transferred Windows runtime:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r acceptance/requirements-test.txt
python -m playwright install --with-deps chromium
python tools/selfcheck.py
python tools/verify.py
```

The full verifier starts its own isolated loopback server/database and requires
all 44 independent acceptance and 39 production tests, with no skips. Chromium,
WebGL, PDF vector checks, offline previews and ten-user concurrency are exercised.
Evidence is retained under `.lab/reports/<UTC-run>/`. For the additional catalog,
confirmed removal and two-finger touch checks, run `python tools/check_catalog_browser.py`.

Latest Linux proof: `.lab/reports/20261023T041133Z/receipt.json`, **PASS**,
including real-time 30-second autosave/debounce/race/idle checks.
Prior Windows reports are historical. Windows was a temporary development host;
the old localhost server is stopped and is not part of deployment.

For isolated Linux development, choose a separate workspace-local data directory:

```bash
export CARDBOARD_DATA_DIR="$PWD/.lab/data/manual-workshop"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Production installs the minimal, fully pinned `requirements.lock.txt`; its direct
runtime dependencies are recorded in `requirements.in`. Production service and
candidate releases are managed by the existing box-webhost controller.

## Use

- Browse starters and paginated user creations publicly. Designs show project
  name and username. The built-in starters belong to Cardboard Studio itself:
  Little gable house, Sky Islands playground and Suspended Courtyard.
- Sign up or log in with a local username/password; no email is required. Editing
  and printable plans require an account. Copy a catalog design into your own
  library to edit it. All user designs are publicly listed; editing, approval and
  exports require the owner's session.
- New designs default to 8 x 10 inches, half-inch builder cells and 3 mm cardboard.
  Click a cell to add/remove it; drag to paint/erase. Use the layer controls to
  navigate empty levels or duplicate a layer. Undo/Redo retain complete strokes.
  Edits and names autosave to SQLite at most every 30 seconds, after a two-second
  editing pause. The editor shows the countdown, Saving, and Saved. A clean timer
  stops at Saved until another edit. Ctrl+S, approval, downloads and leaving the
  editor save pending edits immediately. Usernames are case-insensitive and passwords
  use Argon2id. There is no password recovery/email feature.
- My projects uses saved isometric PNGs. Its X asks for confirmation naming the
  project, then removes it from that personal view; geometry and approvals remain
  stored and the design stays in the public catalog.
- The default viewer shows Isometric/Front/Right together. Explore in 3D provides
  fullscreen, all presets, All/Single/Through/Exploded visibility, and Orbit/Fly.
  Fly: WASD move, Q/E down/up, Z/C turn, drag/arrow keys look. Orbit: drag rotates,
  right-drag pans, wheel zooms. Touch: one finger looks/rotates; two fingers pan
  and pinch moves/zooms. Multitouch does not select cells. Hardware touchscreen
  behavior still benefits from device testing.
- Review the saved revision and draft PDF, then approve it. Later edits preserve
  the immutable approved snapshot. Download an approved PDF or ZIP containing
  exactly project.json, manifest.json, plans.pdf and README.txt.

## Geometry and printing

The only authoritative design is integer occupied `(x,y,z)` cells plus builder
cell side and cardboard thickness. Edge-connected cells at one level form one
continuous cut piece; holes remain holes and corner contacts remain separate.
Floating pieces and disconnected islands are valid. There is no support
inference, physics, automatic correction, union or mesh slicing.

Every layer template within the default 8 x 10-inch footprint fits one Letter
cut page at actual size. Identical layers share a template marked with its copy
count. The calibration square and assembly illustrations use separate pages.
Custom designs exceeding 8 x 10 inches use registered poster sections that are
joined as paper before cutting the continuous physical piece.

Print at **100% / Actual Size**, disable Fit to Page, and measure the 1-inch
calibration square. Preserve empty-layer air gaps. Printer accuracy, kerf,
structural stability and physical connections remain the maker's responsibility.

Gallery PNGs are persisted by canonical document SHA-256. Saved changes prepare
new images; existing transferred designs render once on first request. Gallery
pages reuse those files and conditional HTTP requests without Three.js/WebGL.
The isometric PNG projection may differ in lighting from the interactive viewer.

## Source map

`app/model.py` / `pieces.py`: canonical occupancy and connected cut contours.
`app/store.py`: SQLite transactions, users, sessions, ownership and approvals.
`app/plans.py`: vector cut sheets and assembly plans. `app/previews.py`: PNG cache.
`app/main.py` and `app/static/`: API, accessible editor, gallery and Three.js views.
`deploy/`: Linux managed-hosting profile and guarded initial activation.
`acceptance/` and `docs/`: independent criteria; do not weaken them.
`tests/`: production tests. `CONTRACT_REVISION.md`: authorized product revisions.
