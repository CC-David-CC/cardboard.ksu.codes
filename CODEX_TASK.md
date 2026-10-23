# CODEX TASK — Build and prove Cardboard Studio v0.1.0

## Your role
You are the implementing engineer and the validation operator. Starting with this handoff, implement an attractive, responsive, accessible, local-first web application that enables ordinary people to design cardboard objects by placing square tiles into height-indexed layers. Run it end to end yourself and deliver verifiable evidence. **Do not stop at scaffolding, UI pictures, a green API suite, or a development plan.**

## Outcome
A human opens `http://127.0.0.1:8000`, creates a 12×12×12-inch-or-smaller project, clicks/drags to paint cardboard squares on the current layer, moves up and down through layers, copies and edits them, sees the true geometry in a smooth 3D viewer, inspects it from different angles or flies through it, approves a specific revision, and downloads 1:1 cut sheets and layer-by-layer assembly plans. An automated local agent can follow precisely the same workflow using public local APIs and an actual browser.

## Immutable principles
1. **One physical representation:** square tile occupancy `(x, y, z)` + material measurements. Don't persist meshes, slice polygons, supplementary support geometry, or AI-derived alternate states.
2. **Disconnected and floating valid:** a tile need not touch anything above, below, or beside it. The renderer, validator, printer, and save/reload must never erase/fill/fix it.
3. **Physical boundary:** no tile may extend beyond any of 304800 µm (12 in) in X/Y/Z. Bounds use integer math. No arbitrary number-of-layers cap before the height cap.
4. **Human-first:** editing is accessible and comfortable without coding. Camera/navigation and PDFs are genuine, not placeholder UI.
5. **Offline after installation:** no CDNs, fonts, telemetry, hosted account services, hosted APIs, or AI calls at runtime.
6. **Real validation:** test in Chromium with WebGL active and inspect artifacts rendered by the implemented application. Simulated/fake screenshots are unacceptable.

## Build all of this
- **Local backend:** FastAPI serves page/static files and versioned JSON project CRUD defined in `docs/API.md`, immutable approval snapshots, deterministic geometry manifest, actual PDF plans, and portable ZIP.
- **2D layer editor:** square grid with visible snapping; paint and erase with click and drag; undo/redo; keyboard affordances; editable project name; layer number navigation, add/next/previous and duplicate/copy layer; empty intermediate layers; tile counts, dimensions and remaining height; human entry for cardboard thickness is in millimeters and is converted once into stored integer micrometers; save and reload. UI must allow creating new projects from a landing page.
- **3D inspector:** Three.js continuous component meshes, real mesh geometry with correct proportions, smooth orbit/pan/zoom and controllable fly mode, six orthographic-direction presets plus isometric, current-layer isolation/stack-through-layer, exploded view, tile pick highlight/2D correspondence, and automatic camera framing on nonempty or empty projects. No artificial supports. Readable axes/orientation.
- **Review:** visual approval of exact saved revision, approval record digest, distinct Draft vs Approved status, edits after approval produce a draft without mutating approved revision, human-readable approval summary.
- **Fabrication:** print-ready US Letter cut sheets at actual physical size (each connected cut piece accounted for), clearly labeled assembly pages, per-layer quantities including sparse layers, repeated-pattern grouping where applicable, 1-inch calibration square, page type/revision/dimensions and `Print at 100%, no fit-to-page` notice. An approved bundle has JSON, manifest, PDF, instructions.
- **Agent/QA:** deterministic view URLs, observable render-ready status, screenshot capture for asymmetrical reference object from top/front/side/iso and interior/exploded views, independent PDF vector geometry checks, zero external-network requests, failure receipt, repeatable launch/verify command.

## Exact entry points
- `python -m pip install -r requirements.txt`
- `python -m pip install -r acceptance/requirements-test.txt` for external acceptance dependencies; `python -m playwright install chromium` (if not installed)
- `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`
- `python tools/verify.py` launches an isolated local server with a fresh temp project directory, runs full independent acceptance tests including Chromium and PDF checks, creates a receipt and artifact files, and returns a nonzero exit code on any failure.
- `python tools/selfcheck.py` validates the handoff fixture arithmetic before implementation.

## Hard external acceptance
Maintain the independent `acceptance/` suite; apply the explicit user-directed connected-piece correction in `CONTRACT_REVISION.md`. Implement the exact selectors, routes, response envelopes, and PDF identification specified in `docs/`. After your implementation, `python tools/verify.py` must pass the independent suite and your own production tests. A test skip is not a pass.

## Work gates (complete, verify, then advance)
- G0: inspect handoff; run `tools/selfcheck.py`; establish Python environment, vendored Three.js (include LICENSE), browser availability.
- G1: model/unit validation, canonical normalization, SQLite store and conflict-safe API; prove integer bounds, duplicate rejection, negative values, gaps, floating cells, reload.
- G2: polished 2D builder, accessibility, save/undo/redo, layer navigation, copy; exercise actual UI in browser.
- G3: linked Three.js 3D view, real camera controls, all presets, layer selection, stable multi-angle screenshots; inspect captures and correct visually.
- G4: vector-accurate PDF and portable ZIP; independently inspect cut dimensions and item counts; render all PDF pages to inspect layout/cropping, including large test.
- G5: immutable approval, revision checks, approved/draft separation; demonstrate approved export survives subsequent draft modifications.
- G6: run full isolated acceptance, inspect all evidence, fix regressions; rerun from clean workspace with no internet requests. Produce final receipt and concise audit.

## Proof required from your final Codex response
1. Implementation commit/diff summary and exact start commands.
2. `python tools/verify.py` exit status and precise test counts; production tests separately.
3. Evidence directory path and manifest of files: UI start, layer editor, top/front/side/iso, exploded/interior, approved-state, representative PDF page renders, full `plans.pdf`, approved `bundle.zip`, and `visual-review.md` with actual inspection observations.
4. Actual independent facts: project dimensions, tile total, floating tile at z=100, number of PDF cut rectangles, printed square point size, approved revision SHA-256, and impact of an edit after approval.
5. Any remaining limitations, warnings, browser support or print constraints. Do not overclaim physical structural stability: it is intentionally not assessed.

## Clarification hierarchy
Respect product intent and these invariants; choose smallest sound implementation. You are authorized to make minor UI/design decisions without asking. If an internal design breaks invariants, revise the abstraction, not patch the special case. Do not ask for confirmation before progressing through gates.


## User-directed fabrication correction

`CONTRACT_REVISION.md` supersedes the original one-tile-per-cut interpretation. Grid cells are builder units only. All edge-connected cells at each Z form one continuous physical cardboard piece with exterior and hole cut paths. Render and export remove internal tile seams. The original acceptance tests have been explicitly corrected at the user's request, without skips or test-only app behavior.

## User-directed accounts and gallery revision (2026-10-22)

The user requested local username/password signup, login/logout without email, private project libraries with real isometric previews, a public curated examples home page, SQLite persistence for about ten concurrent users, and default cycling of Isometric and Top only. This explicitly supersedes anonymous JSON storage and the original no-accounts restriction. The user authorized deleting the prior test projects. Acceptance geometry/PDF/approval criteria remain intact; authentication fixtures and creation routes are adapted and nine account/gallery/concurrency acceptance cases are added. See CONTRACT_REVISION.md.

Latest user direction: default footprint is 8 x 10 inches; calibration has a separate page; the default viewer shows Isometric/Front/Right simultaneously. Cycling is removed. The optional large explorer supports real fullscreen and Z/C turning in addition to WASD and Q/E. See CONTRACT_REVISION.md for the explicit contract revision.
