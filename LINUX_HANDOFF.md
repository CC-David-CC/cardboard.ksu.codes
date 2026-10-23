# Linux production handoff

Linux hosting is now the sole target. The Windows server was temporary and has
been stopped. The application has passed Linux validation on box-webhost:
44 independent acceptance + 38 production tests, no failures/errors/skips;
extended Chromium/PDF/offline/concurrency checks passed. Proof is retained in
`.lab/reports/20261023T034240Z/`.

See README.md for use/test instructions and deploy/STORAGE.md for the recorded
source, release, SQLite, preview-cache and backup paths. Source of record is
`dflanag3@box-git:/srv/data/git/cardboard.ksu.codes.git`, branch main.

The live service uses a fresh Linux runtime and persistent state under
`/var/lib/cardboard-studio`. Do not transfer Windows virtual environments or
browser binaries, replace the live database during a code deployment, or assume
Git contains accounts/projects. Initial data was transferred privately using
SQLite's consistent backup API and integrity checked. The old Windows reports
remain historical evidence.

The prior laptop-transfer guide follows for historical reference only; production
operation follows deploy/STORAGE.md and the box-webhost managed controller.

---

# Cardboard Studio - Linux handoff

Linux is the target platform going forward. This guide supersedes the old
Windows/PowerShell setup examples. The latest completed application validation
was on Windows: **44 independent acceptance + 36 production tests passed, no
skips**. Linux validation must be run on the destination laptop; it has not been
claimed here.

## What to move

The easiest option is the complete `cardboard-studio-linux-*.zip` in `.handoff/`.
It extracts to one `cardboard-studio/` folder. It contains the application,
vendored Three.js and license, static example PNGs, saved accounts/projects,
tests, tools, contracts, this guide and historical validation evidence.

Alternatively, copy this entire workspace folder. Keep this structure:

```text
cardboard-studio/
  app/                    # Python, HTML, JS, CSS, vendor modules, preview PNGs
  project-data/
    studio.sqlite3        # ALL accounts, password hashes, projects, approvals
  acceptance/             # Independent tests, fixtures and integrity registry
  tests/                  # Production tests
  tools/                  # Verifier and preview/transfer maintenance commands
  docs/                   # Product and API contracts
  .lab/                   # Historical proof; optional for runtime, keep for audit
  requirements.txt
  pytest.ini
  AGENTS.md
  CODEX_TASK.md
  CONTRACT_REVISION.md
  README.md
  LINUX_HANDOFF.md
  BLOCKERS.md
```

**Do not omit `project-data/` to save space.** Source code alone does not carry
your accounts or designs. `project-data/` is intentionally ignored by Git, so a
Git clone/push by itself will not transfer your data. Keep the transfer archive
private: it contains the account database, including session records.

Do not copy a Windows Python installation, virtual environment or Playwright
browser cache. Reinstall those on Linux. `__pycache__/`, `.pytest_cache/`,
`.venv/`, `.lab/data/` and older `.handoff/` output are omitted from the archive.
No Docker, Node application runtime, cloud service, AI or API key is needed.

## Database safety

The Windows server was stopped before preparing this handoff. SQLite integrity
was `ok`, and its WAL was checkpointed. The archive builder also uses SQLite's
backup API and checks the resulting standalone database before packaging it.
That snapshot needs no Windows WAL/SHM files.

If manually copying again later, stop the server first and copy the complete
`project-data/` directory, including any `studio.sqlite3-wal` / `-shm` sidecars
present. Never copy just the main database while a writer is running. The
provided archive builder handles a consistent SQLite backup explicitly.

Existing usernames/passwords continue to work. A fresh Linux browser should log
in normally; no browser profile or old cookies need to be transferred. Default
storage is resolved relative to the application, so moving/renaming its parent
folder does not require editing Windows paths.

## Install on Linux

The commands below target Ubuntu 24.04 / Python 3.12, a suitable baseline for
the pinned dependencies. Other distributions need equivalent system packages.
Use Python **3.11 through 3.13** for this handoff; Windows proof used 3.13. Do
not upgrade the pinned dependencies as part of the move.

```bash
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip unzip poppler-utils
python3 --version
```

Copy the ZIP to the laptop, then replace the archive path below with its actual
location. Extract into an empty destination, not on top of another installation:

```bash
mkdir -p ~/Projects
unzip /path/to/cardboard-studio-linux-TIMESTAMP.zip -d ~/Projects
cd ~/Projects/cardboard-studio
python3 tools/check_handoff.py
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r acceptance/requirements-test.txt
python -m pip check
python -m playwright install --with-deps chromium
```

The hash check applies to the packaged snapshot, before editing files or
starting the application. System browser dependencies can require sudo during
installation; run the application as your ordinary user. The first install
requires internet for Python packages/browser binaries. Runtime then stays
local. Do not run `pip` or the app with sudo.

The virtual-environment commands follow the
[Python packaging guide](https://packaging.python.org/en/latest/guides/installing-using-pip-and-virtual-environments/).
Browser installation follows the
[Playwright Python browser guide](https://playwright.dev/python/docs/browsers).
The bundled Playwright 1.56.0 CLI was also checked for `--with-deps` support.

## Check the transferred data and run

With the virtual environment active, check database integrity without showing
private records:

```bash
python - <<'PY'
import sqlite3
from pathlib import Path
p = Path('project-data/studio.sqlite3')
assert p.is_file(), 'Missing transferred database; do not create a new empty one'
with sqlite3.connect(p.as_uri() if p.is_absolute() else p) as db:
    result = db.execute('PRAGMA integrity_check').fetchone()[0]
    assert result == 'ok', result
    print('Transferred database integrity: ok')
PY
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** on that laptop. Log in with an existing account,
open My projects and confirm old designs and approval states. Test a new edit,
reload, download a PDF and open its ZIP. The server stays in the foreground;
**Ctrl+C** stops it. Activate `.venv` again in each new terminal.

Optional custom data location, set before starting the server:

```bash
export CARDBOARD_DATA_DIR=/absolute/path/to/the/transferred/project-data
```

An incorrect data path creates a new empty database. If projects appear missing,
stop and check this path before making replacement accounts/projects. No
database migration is needed solely for moving from Windows to Linux.

## Validate on the new laptop

From the project root, with `.venv` active:

```bash
python tools/selfcheck.py
python tools/verify.py
```

The full verifier runs Chromium and PDF checks against its own temporary local
database, then removes that test data. It does not modify real projects. Require
exit status 0, receipt status PASS, **44 acceptance / 36 production**, zero
failures/errors/skips and successful extended checks. New proof appears under
`.lab/reports/<UTC-run>/`. Inspect its screenshots and PDF renders on Linux;
the old receipts' absolute Windows paths are historical evidence, not runtime
configuration. Current detailed proof:

- `.lab/reports/20261022T215502Z/validation-report.md`
- `.lab/reports/20261022T215502Z/receipt.json`
- `.lab/reports/20261022T204655Z/visual-review.md` (complete unchanged PDF review)

Tests use software WebGL for reproducible captures; they do not require a CUDA
GPU. Normal interactive 3D uses the browser's WebGL support. Headless tests need
no graphical desktop. Playwright installs its own Linux Chromium. Poppler is
available through `pdfinfo` and `pdftoppm` for independent print-page inspection.

## Current product behavior to preserve

- Integer occupied cells plus tile size/thickness are the authoritative design.
  Edge-connected cells become one solid cut piece, holes remain holes, corner
  contacts stay separate. Builder tiling is not printed as cut divisions.
- Default footprint 8 x 10 inches, half-inch builder cells, 3 mm cardboard.
- Fixed Isometric/Front/Right viewer; Through/Fly defaults. Expanded explorer has
  fullscreen, WASD movement, Q/E elevation, Z/C yaw and inspection modes. No cycle.
- Click an occupied tile again to remove it. Undo/Redo are in the layout editor.
  Autosave writes SQLite; there is no Save project button.
- Local username/password signup/login/logout, private projects and examples.
- Home examples load static PNGs. My projects previews render saved designs.
  Rebuild public PNGs only after changing example geometry/style:
  `python tools/build_example_previews.py` with the local server running.
- Identical XY layers share one full-size cutting template labeled with levels
  and copy count. Physical piece inventories include every copy. Oversized
  templates use joined paper sections, never builder-tile cut divisions.
- Immutable approvals; later draft edits preserve the approved source snapshot.
  ZIP includes exactly project.json, manifest.json, plans.pdf and README.txt.
- No runtime internet, AI, inferred supports or structural-stability claims.
  Print at 100%, measure calibration, preserve sparse layer air gaps.

## Back up, stop and hand off again

Stop with Ctrl+C. To release browser GPU resources too, close Cardboard Studio
editor tabs: stopping FastAPI alone does not stop an already loaded WebGL page.
Close verification browsers if a test run is interrupted.

With the server stopped, generate another portable snapshot:

```bash
python tools/create_handoff.py
```

It writes a timestamped ZIP and archive SHA-256 under `.handoff/`, including a
fresh database backup, all source, assets, contracts, tests and evidence. The
archive includes a per-file `TRANSFER_MANIFEST.json`; `tools/check_handoff.py`
validates it after extraction. Existing historical reports are retained. The
original `SHA256SUMS.txt` belongs to the original handoff and is not the current
application checksum registry; use the transfer manifest for the moved snapshot.

Continue Linux development by reading AGENTS.md, CODEX_TASK.md,
CONTRACT_REVISION.md, docs and the unchanged independent acceptance suite.
Do not weaken tests to accommodate platform differences; investigate and document
any real portability issue. Linux completion requires a new successful run.
