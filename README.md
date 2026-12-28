**[Open Cardboard Studio](https://cardboard.ksu.codes/)** · [WebOS integration](WEBOS.md) · [Hosting](deploy/EDITION.md)

Use your [ksu.codes](https://ksu.codes/) account on either site. Cardboard opens automatically after sign-in on the small desktop. The right-hand Apps menu also offers Files, VectorCraft and Account Management. On the full site, choose **Applications → CAD → Cardboard Studio**. Both open the same private **My projects** library.

<div align="center">

# Cardboard Studio

### Draw a layer. Explore the shape. Print something you can make.

A browser workshop for designing layered cardboard objects, inspecting them in 3D,
and exporting full-size cutting outlines and assembly plans.

**[Open the workshop](https://cardboard.ksu.codes)** · **[Run locally](#run-locally)** · **[How it works](#how-it-works)** · **[Documentation](#documentation)**

</div>

![Cardboard Studio workbench showing a layer editor alongside isometric, front, and right views of a layered cardboard house](docs/screenshots/workbench.png)

## From square cells to real cardboard pieces

Paint square cells on individual layers. Cardboard Studio turns each edge-connected
shape into a continuous physical cut piece, preserving its holes and the spaces
between layers. Inspect the result from several angles, approve a saved revision,
and download the plans.

- **Draw and revise.** Paint, erase, duplicate layers, undo and redo. Use **Save** or Ctrl/⌘+S to store a revision.
  The workshop asks about unsaved changes before closing or fabrication.
- **See three views together.** Isometric, front, and right views stay beside the
  editor. Open the larger explorer for orbit, fly, fullscreen, and exploded views.
- **Print at actual size.** Vector PDF templates preserve exterior outlines and holes.
  Identical layers share a template with a copy count. Oversized pieces use registered
  paper sections.
- **Keep an approved version.** Approval freezes the saved revision. Later edits create
  a new draft while its approved PDF and ZIP remain available.
- **Make a kit from your drawing.** In **Fabricate**, select a saved revision, then **Preview PDF & placement list**. Download the PDF, individual Illustrator sheets or **Complete kit .zip** with the project, plans and laser sheets. Print at 100% and measure the calibration page first.
- **Open a design file.** Choose **From Files** or **From device** in **My projects**. WebOS validates a Cardboard `project.json` or kit `.zip` up to 32 MiB. It opens the design as an unsaved copy. Save it to make your own revision. Approvals stay with the original.
- **Keep a copy online.** In **Fabricate**, choose Kit, Plans or Sheet and click **Save to Files**. Pick a folder and a new name. Existing files are preserved.
- **Find your work again.** Reopen the design in **My projects**. The Files service stores project revisions in PostgreSQL. Browser downloads go to your device.

## Start with an idea

The WebOS study library has ten architectural models plus three classic examples. The earlier studies show different ways to work with layers, including a little gable
house, a floating-island playground, and a suspended courtyard. Copy a study into
your own library or start with a blank sheet.

![Starter gallery featuring Little gable house, Sky Islands playground, and Suspended Courtyard](docs/screenshots/gallery.png)

## Explore before you cut

The large viewer offers seven camera presets, orbit and fly navigation, and
All / Single / Through / Exploded layer modes. Desktop keyboard and touch controls
are available. Floating pieces and empty layers remain part of your design.

![The real Three.js explorer showing the layered gable house](docs/screenshots/explorer.png)

<details>
<summary>See the exploded layers and a real cut sheet</summary>

![Exploded view separating the house into its individual cardboard layers](docs/screenshots/exploded.png)

![A generated US Letter cut sheet with an actual-size outline and copy quantity](docs/screenshots/cut-sheet.png)

Screenshots were captured from the actual application using the built-in house
and a disposable local demo account. The cut-sheet image is rendered from the
application's PDF, not a mockup. Images shown in a browser are previews; print
the downloaded PDF at **100% / Actual Size** and measure its calibration square.

</details>

## Run locally

The following setup runs the classic standalone reference with a separate disposable database. Its local accounts, public catalog and autosave behavior belong to that version. For the hosted edition, use [the WebOS release guide](deploy/EDITION.md).

Use **Python 3.11–3.13** on Linux. Python 3.12 is used by the managed production
host. Both editions use WebGL 2 when available. If it is blocked or lost,
a Canvas 2D renderer displays the same 3D model on the CPU. Editing and
exporting remain available even if both preview methods fail.

```bash
git clone https://github.com/CC-David-CC/cardboard.ksu.codes.git
cd cardboard.ksu.codes
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock.txt
export CARDBOARD_DATA_DIR="$PWD/project-data"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. Browse the starters, then create a local account
to edit designs and download plans. No email or external account is required.
Your account and designs belong to this installation. Keep `project-data/`
outside version control and back it up if you want to preserve your work.

Application assets work offline after dependencies have been installed. Browser
installation for development checks requires a download as a separate setup step.

## How it works

1. **Choose the material.** New projects default to an 8 × 10-inch footprint,
   half-inch builder cells, and 3 mm cardboard thickness.
2. **Draw your layers.** Click or drag to place and remove cells. Navigate empty
   levels or duplicate a layer; use undo/redo to revise it.
3. **Inspect the model.** Compare the three simultaneous views, then open the
   explorer to look inside or separate the layers.
4. **Review and approve.** Inspect the saved draft and its PDF. Approve the exact
   revision you intend to make.
5. **Download and build.** The approved ZIP contains `project.json`, `manifest.json`,
   `plans.pdf`, and `README.txt`. Print at actual size and check the calibration.

**Model:** integer occupied `(x, y, z)` cells, builder-cell side, and material
thickness are the authoritative design. Contours and render meshes are derived.
Edge-connected cells on one level form a single cut piece; diagonal contacts and
separate layers remain separate. The maximum envelope is 12 inches on each axis.

**Accounts and catalog:** projects use local username/password accounts, with
Argon2id password hashing and owner-authorized editing, approval, and downloads.
User designs are listed in the public catalog. Removing a design from your
personal shelf does not delete it from that catalog. There is no email-based
password recovery.

**Making limits:** the app does not assess structural stability, infer supports,
choose physical connections, or compensate for cutting kerf. Plan your assembly
method and preserve intended air gaps. Printer scaling must be checked physically.

## Development and validation

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt -r acceptance/requirements-test.txt
python -m playwright install --with-deps chromium
python tools/selfcheck.py
python tools/verify.py
```

The verifier starts an isolated local server and disposable SQLite store. It
exercises the independent acceptance suite, production tests, Chromium/WebGL,
PDF geometry, approval consistency, autosave, and concurrent users. Reports go
under `.lab/reports/<UTC-run>/`; it never needs the live site's account database.

To refresh the README screenshots from a clean demo installation:

```bash
python tools/capture_readme.py
```

## Documentation

| Guide | What it covers |
| --- | --- |
| [Physical model](docs/MODEL.md) | Coordinates, units, bounds, and revision rules |
| [API](docs/API.md) | Project, approval, and export contracts |
| [Browser interaction](docs/UX_AND_BROWSER.md) | Editing, navigation, and accessibility |
| [PDFs and validation](docs/PDF_AND_VALIDATION.md) | Cut outlines, actual-size printing, and evidence |
| [Validation matrix](docs/VALIDATION_MATRIX.md) | Independent acceptance criteria |
| [Operations guide](docs/OPERATIONS.md) | Existing Linux hosting and development notes |
| [Storage and deployment](deploy/STORAGE.md) | Managed releases and persistent data |
| [Product revisions](CONTRACT_REVISION.md) | Changes to the original design contract |

`app/` contains the application. `app/static/` contains the interface and
vendored Three.js. `tests/` and `acceptance/` contain production and independent
checks. Persistent accounts, sessions, and project databases are not published.

## License

[**Codi License 1.0**](LICENSE): preserve attribution, share corresponding source
for distributed versions and hosted modifications, and accept the network
maintenance and upgrade participation terms. Read the license before installing
or using the software. This is a custom license.

Third-party dependencies retain their own licenses, including the
[Three.js MIT notice](app/static/vendor/LICENSE).
