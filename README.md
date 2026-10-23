# Cardboard Studio

A working local workshop for drawing square builder cells in sparse height
layers, inspecting the true geometry in 3D, approving revisions, and printing
actual-size cut sheets. FastAPI + plain JavaScript + locally vendored Three.js.
Local username/password accounts with SQLite. No build step, cloud, email, API key, AI, or runtime internet access.

## Install and run

**Linux is the target platform going forward.** See [LINUX_HANDOFF.md](LINUX_HANDOFF.md)
for the complete laptop transfer, database preservation, Linux installation,
validation and shutdown instructions. Move the whole project, especially
`project-data/studio.sqlite3`; a source-only Git copy omits saved data.

Python 3.11 through 3.13 is the handoff baseline (validated here with 3.13 on Windows;
run the verifier again on Linux). Linux quick start after installing Python/venv:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -r acceptance/requirements-test.txt
python -m playwright install --with-deps chromium
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>. Leave the terminal running; Ctrl+C stops the server.
The runtime is entirely local after installation. Three.js r180 is included in
`app/static/vendor/` with its MIT license. OrbitControls has only its bare
`three` import changed to the relative local module path. Node is not needed.

Accounts, sessions, private projects and immutable approvals live in
`project-data/studio.sqlite3`. To choose another local directory, set
`export CARDBOARD_DATA_DIR=/absolute/path/to/project-data` before starting on Linux.
On Windows use `$env:CARDBOARD_DATA_DIR`. SQLite uses WAL, a 10-second busy timeout,
foreign keys and short write transactions. Passwords use Argon2id hashes; random
7-day sessions use HttpOnly, SameSite=Lax cookies (Secure when served over HTTPS).
Logout revokes the server session. Usernames are case-insensitive, unique and
3-32 letters/numbers/underscores/dashes. Passwords are 8-128 characters.
Failed logins are limited per username and client address over 15 minutes.
The home gallery is public; personal projects and every export require their
owner's session. Other users receive 404 for private project identifiers.

Open the home page to explore the house, wandering arch and Future Shock
pavilion. Sign up without email confirmation, then make private copies of examples
or create a blank project. **My projects** shows real isometric previews of saved
projects; click one to continue editing. No external account service is involved.
The public home-page examples load pre-rendered PNG files from
`app/static/previews/`; they do not load Three.js or create WebGL contexts.
Browsers revalidate unchanged images with ETags. Personal project thumbnails reuse the saved preview until the design changes. To refresh
public previews after editing example geometry or its visual style, run a local
server and `python tools/build_example_previews.py` once; commit/distribute the
resulting PNG files and index with the app. Tests detect stale example images.
Ten simultaneous accounts performing 50 revision-checked saves, approvals,
logout/login and reload are exercised in every full verification run. An additional
load check saves 50 complete house documents (5,110 cells in 59 layers each)
across ten simultaneous accounts, then verifies their approved revisions and
private libraries.

The previous anonymous test JSON projects were removed at the user's request.
They are not silently imported or shared with any new account. Examples are
occupancy-only templates in `app/examples.py`; editing a copy never changes the
collection. To back up the database, stop the server and copy `project-data/`,
or use SQLite's online backup API while running (do not copy only the database
file while its WAL may contain recent writes). There is no password-recovery or
email feature. Keep the default localhost binding for this local installation.

## Use

1. Sign up or log in, then open **New project**. Choose tile side, cardboard thickness in **millimeters**, and footprint in
   cells. New projects default to a full **8 x 10-inch printable area on Letter paper** (16 x 20 half-inch
   builder cells). Custom footprints up to 12 inches per axis remain supported.
2. Click a square to add it; click it again to remove it. Drag from an empty
   square to draw, or from a filled square to erase. Grid row 0 is at the
   front/top. Enter/Space toggles a focused cell. Undo/Redo sit inside the layout
   editor. The optional Erase tool remains available for deliberate bulk erasing.
3. Enter any valid layer number, including an empty layer. Next/Previous move
   one physical layer. New layer finds the next empty layer. Duplicate copies
   occupancy into the next empty layer; it never adds supports.
4. Undo/Redo operates complete drag strokes. Ctrl+Z, Ctrl+Shift+Z, and Ctrl+S
   are available when focus is outside a text input. Rename changes the project
   name. Changes save automatically after a short pause into your account in
   local SQLite storage. There is no Save project
   button. The visible status reports waiting, saving, saved, or a save error.
   Edits made during an in-flight save are preserved and saved next.
5. See **Isometric, Front and Right simultaneously** in the default viewer.
   These fixed views always show all geometry through the current layer. Click a
   physical piece to select it in the grid. There is no automatic view cycling.
6. Click **Explore in 3D** (or a view label) for a larger inspector. Its top
   toolbar offers presets, Orbit/Fly and All/Single/Through/Exploded visibility.
   **Fly is default**: click the canvas, WASD move, Q/E down/up, Z/C turn left/right,
   drag or arrow keys look. Orbit supports drag, right-drag pan and wheel zoom.
   **Fullscreen** fills the screen; the same button exits. Close returns to the
   three-view layout. All controls sit above the expanded canvas.
7. Review the model and draft PDF, then approve the saved revision. Approval
   records the canonical document SHA-256. Pending autosaves finish before
   approval. Later edits show Draft while the prior approved snapshot remains
   available. Reapproving preserves earlier snapshots in storage.
8. Download the approved PDF or portable ZIP from the visible review area.
   The ZIP contains exactly project.json, manifest.json, plans.pdf, README.txt.

View links support `?view=iso|front|back|left|right|top|bottom&layer=100&mode=all|single|through|exploded&nav=fly|orbit&explore=on|off`.
These parameters change the view only. Refresh reloads saved geometry.
Unsaved navigation away from a project triggers the browser's native warning.

## Model and printing

The authoritative design is only integer tile occupancy plus tile size and
material thickness in micrometers. Document XY maps to Three.js XZ; physical Z
maps to Three.js Y. The inspector renders continuous meshes at exact material thickness, without
internal cell seams or faces. The tile grid remains in the builder only.
Floating pieces, islands, and empty intermediate layers are valid. The viewer
lattice and axes are guides, never exported as physical parts. There is no
physics, support inference, union, slicing, or automatic geometry correction.

Cut sheets use US Letter (612 x 792 pt). Each edge-connected shape on a layer is one continuous cardboard piece.
Cut only the exterior and hole outlines. Internal grid edges are never cut;
corner contact does not connect pieces. Builder cell size is exactly
tile_size_um / 25400 * 72 points. Large pieces use registered 8 x 10-inch paper
sections: join the paper template, then cut one continuous cardboard shape. Assembly diagrams are marked NOT TO SCALE,
group repeated patterns with explicit indices, and inventory the air gaps.
Identical XY layers share one full-layer cutting template labeled with their
levels and **Print N copies**. All separate pieces and holes appear on the same
layer template in their original positions. Physical inventory counts every copy.
For oversized templates, print each registered paper section N times.
The first page carries a 1-inch calibration square and print instructions;
cut pages reserve the whole 8 x 10-inch window for physical outlines. An 8 x 10-inch
connected piece fits one cut page. Print cut sheets at **100% / Actual Size**, disable Fit to Page, and measure the
1-inch calibration square before cutting. No kerf or material compensation is
applied. Software dimensions do not guarantee your printer's mechanical accuracy.
Structural stability and how to connect floating tiles remain the maker's work.

Any connected piece too large for printable Letter area uses labeled,
unscaled poster sections. Dashed registration marks are paper guides, not cuts.
See `CONTRACT_REVISION.md` for the user-directed fabrication correction.
Existing saved occupancy and approval digests stay valid; regenerated exports
use connected-piece fabrication. Prior evidence files remain historical artifacts.

## Validate

```powershell
python tools/selfcheck.py
python -m pytest tests -q
python tools/verify.py
```

The self-check verifies the revised acceptance file hashes, fixture cell
arithmetic, and independent connected-piece counts. The original integrity
registry is archived under `.lab/contract-history/`.
The verifier starts a fresh loopback server with a workspace-local temporary
project directory, runs all **44 black-box acceptance tests covering accounts, galleries, ten concurrent users, the corrected piece contract and viewer defaults** with
real Chromium/WebGL and PyMuPDF vector checks, runs production unit tests, and
returns nonzero on failures or skips. Artifacts and honest PASS/FAIL receipts go
to `.lab/reports/<UTC-run>/`. Browser downloads, screenshots, contact sheet, PDFs,
ZIP, test XML and logs are retained. Project test data is removed afterwards.
Production tests cover strict input types, canonical normalization, boundaries,
concurrent conflicts, atomic persistence, archived approvals and PDF geometry.

See the latest report's `visual-review.md` for actual image inspection findings.
Validation runs use Chromium's SwiftShader WebGL backend for reproducibility;
desktop GPU output may differ slightly. Current Chromium is the tested browser;
WebGL is required. PyMuPDF emits upstream SWIG deprecation warnings on Python
3.13; these do not skip tests or alter results.

## Source layout

- `app/model.py`: normalization, digest, shared occupancy traversal and manifest.
- `app/store.py`: SQLite transactions, Argon2id accounts, sessions, ownership and approval archive.
- `app/examples.py`: three curated, occupancy-only starter designs.
- `app/static/geometry.js`: shared inspector and gallery mesh construction.
- `app/pieces.py`: exact integer contours and edge-connected physical pieces.
- `app/plans.py`: deterministic continuous cut outlines and assembly plans.
- `app/main.py`: local API, same-origin write policy, PDFs/ZIP and static hosting.
- `app/static/`: accessible layer editor, unified document state, Three.js viewer.
- `tests/`: production unit tests, separate from the protected acceptance suite.
- `acceptance/` and `docs/`: independent tests and contracts, corrected under the
  explicit user instruction recorded in `CONTRACT_REVISION.md`.

The extracted handoff did not contain a Git repository. The validation report
includes a source inventory with SHA-256 hashes for the delivered implementation.

Latest user direction: default footprint is 8 x 10 inches; calibration has a separate page; the default viewer shows Isometric/Front/Right simultaneously. Cycling is removed. The optional large explorer supports real fullscreen and Z/C turning in addition to WASD and Q/E. See CONTRACT_REVISION.md for the explicit contract revision.

## Public design catalog

Open `/catalog` for the paginated collection of all users' designs, labeled with project name and username. The three built-in examples belong to the application and are credited to Cardboard Studio. Anyone can browse; log in to copy a design into your own account. Editing and exports require the owner's session. On My projects, the X asks for confirmation naming the project, then removes it from that personal view. The design and approvals remain stored and the design remains in the catalog.

Explorer touchscreen: one finger looks around in Fly or rotates in Orbit. Two fingers pan; pinch moves forward/back in Fly and zooms in Orbit. Touch gestures stay within the canvas and do not select builder cells. Mouse and keyboard navigation remain available.

User preview PNGs are stored under the local project-data/previews directory by document SHA-256. Saved edits prepare a new snapshot. Existing transferred projects generate their first PNG once when requested. Gallery pages serve those saved images without Three.js or WebGL; unchanged documents reuse the existing file.

## Source repository

The project is hosted on box-git at `dflanag3@box-git:/srv/data/git/cardboard.ksu.codes.git`, branch `main`. The planned website hostname is `cardboard.ksu.codes`; a Git push does not deploy the website. Accounts, saved projects and sessions are excluded from Git: transfer `project-data/` privately using the database backup instructions when deploying.

Latest completed Windows validation: `.lab/reports/20261023T025854Z/receipt.json`, 44 independent acceptance and 38 production tests passing, no skips, with successful extended browser, PDF and concurrency checks. Linux validation remains required on the target host.
