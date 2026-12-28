# Cardboard Studio in WebOS

See [the current hosting guide](deploy/EDITION.md) for the two entry points, the shared database, and the source pins. The platform review below describes the original storage design.

## Two platform features to reuse

Source review on 2026-12-15 against WebOS `01f69992619c79bcdb42d89ebec3107f9e349808` and Storage `612c0f485ff3a1710e4587c96bfba679dad82bb4`. Paths below are relative to the WebOS checkout. These are platform contracts. The separate qualification report records what passed on the assembled candidate.

### PostgreSQL can reconstruct an accepted project from app-owned rows

Use `createAppProjectStore` in `assembly/viewer/binary-studio.mjs` with the authenticated workspace's Files client. The signed operations are `project-list`, `project-open` and `project-save`. Pass the UUID and opaque `acceptedRevision` back unchanged. An unchanged save can return the same revision.

In `platform/storage/migrations/postgres/` read the following in order.

* `GENERATED-PROJECTS.md` and `026_generated_projects.psql` explain the registered writer and reader. Each revision pins a codec. `webos_files.revision_bytes` reconstructs and checks its length and SHA-256.
* `027_codec_normalization.sql` defines `webos_files.write_generated`. It checks the reader's output against submitted facts in the same transaction.
* `032_app_projects.sql` defines `require_app_project`, `current_app_project`, `list_app_projects`, `open_app_project` and `save_app_project`. The writer runs **before** the Files revision insert. Use a deferred composite foreign key on subject, item and ordinal. The catalog has no Files location. It shares quota and writer locking with Files.
* Migrations 037–040 cover release and command-only access. Migration 051 calls each app's private cleanup. Migrations 052–053 enforce recovery restrictions. Use the current authenticated actor even for older editions.

Store Cardboard dimensions and occupied cells once per accepted revision. Derive contours, meshes, templates and thumbnails. No second serialized project, My Files copy or SQLite fallback. Keep the canonical approval digest from `app/model.py` separate from the hash of PostgreSQL's actual UTF-8 bytes. The reference fixed-codec wrappers and dispatcher are in `apps/accounting/server/migrations/018_app_projects.psql` and `apps/accounting/server/__init__.py`. Cardboard has no team bindings.

### Signed Files requests can stream private downloads

Use `files.request(operation, {resource: 'cardboard-studio', ...fields}, null, true)`. The fourth argument selects a binary response. See `platform/storage/src/webos_storage/client.mjs`, especially `request`, `#requestCaptured` and `postBinary`. The client authorizes the exact request and verifies length, hash and account validity. It returns `data`, `sha256` and revision metadata.

Register the resource in `scripts/run_development.py`. Derive the owner from the signed principal, authorize the requested edition and generate each export from that single snapshot. Return `webos_storage.http.ReadResponse(fd, size, sha256, binary=True, revision=token)` with a rewound descriptor and bounded output. The handler in `platform/storage/src/webos_storage/http.py` meters the transfer, sends `Cache-Control: no-store`, byte count, digest and revision, and closes the descriptor. The platform binary limit is 128 MiB.

Use the verified bytes for a temporary browser download and revoke the object URL. Keep credentials in the host. No public route, persistent preview folder, share link or public hash URL is needed.

## Manual saving in WebOS

The December 15 student-workflow decision supersedes the earlier timed autosave for this integration. The standalone editor retains its existing policy. A new grid or starter begins as an unsaved private draft. **Save**, Ctrl+S and Command+S each request one snapshot. A later stroke stays unsaved, even if a previous request is still in flight. Editing, undo, redo, time passing and 3D inspection never send a save. The window, sign-out and My projects prompts offer Save, Discard and Cancel. Closing a browser tab uses the browser’s own leave warning.

Fabrication asks for a deliberate save before preparing an edited design. Approval refers to a saved revision. A later Save leaves that approval intact. A stale window can keep its draft under a new private ID, or explicitly reload the current version. For an uncertain write the editor checks the server before offering a retry. It does not persist a local copy or move edits between accounts.

## What runs inside WebOS

Launch **Apps → CAD → Cardboard Studio** with a registered WebOS session. My projects starts empty and shows only projects that student has saved. New project opens a blank grid. Saving updates that project's revision history, even after renaming it. Archive and Restore are reversible.

**Browse 10 studies** opens a separate library on demand. The five pairs are Vernacular cottages, Classical halls, Mediterranean courts, Modernist pavilions and Brutalist galleries. Each second version keeps the same building and adds terrain beneath it. Compare the pair on a 6 × 6 inch grid with ¼ inch cells and 4.5 mm board. The three earlier built-in exercises are available separately under a collapsed heading. No design or account comes from the live site.

**Explore 3D** uses the viewer without a project ID. **Edit a copy** opens a new unsaved grid. Change the name with the pencil and choose Save to keep it. Reopening a study gives a fresh copy with no approval or other student’s edits. If a name is already on your shelf, a new copy or blank grid suggests the first available number, such as **Gable Cottage 2**. The name is editable. A project keeps its identity when renamed. There are no public designs, recipients, teams, exchange actions, legacy links, independent sign-in or separate project cookies. The production website and its data are unrelated to this build.

The desktop mounts `webos/index.mjs` with the native project client. The workshop uses an isolated same-origin frame. It obtains project operations from the mount and stores the current draft and undo history in memory. The working document has six fields. All geometry, inventory, thumbnail and printable shapes come from occupied cells. Credentials stay with the WebOS host. Closing the window stops new thumbnail requests and gives in-flight signed previews up to 1.5 seconds to finish. Sign-out cannot be held indefinitely by a slow preview. Disposal frees the workshop, its listeners, URLs and WebGL contexts.

Install the packaged PostgreSQL dependencies before the two Cardboard migrations. Apply `server/migrations/001_projects.psql` and then `002_review.psql` with the restricted runtime role supplied as the psql variable `files_role`. The first registers the codec, scoped facts and retirement hook. The second adds shelf and review functions, immutable approvals and read authorization. The app must also be admitted under the platform's release policy. No migration imports old accounts or projects. The tested, disposable install order and commands are in `tests/cardboard/` in the parent repository.

## Model and sheet preparation

* Start on layer 0. Drag Outline for a room, Wall for a straight segment and Slab for a solid panel. Heights and window sills are counted in layers. Door and Window remove material. Fill needs an enclosed space. Add finds a free layer. Repeat refuses to overwrite another layer. Terrain steps inward one cell at a time.
* Each direction is bounded by 12 inches. Sparse heights remain empty. The editor, signed saves and laser preparation enforce limits of 4,096 occupied levels, 250,000 cells and 16,384 separate pieces. The preview rejects excessive work before issuing a partial job. The project transport limit is 32 MiB and the signed binary limit is 128 MiB.
* The default [KSU fabrication profile](https://campus.kennesaw.edu/colleges-departments/cacm/docs/fusion-laser-cutter-standard-usage-guide-compressed.pdf#page=3) arranges every physical copy in landscape orientation on 24 × 36 inch stock. The alternate is 36 × 48 inches. The packer uses integer micrometers, unrotated bounding boxes, ⅛ inch clearance and ⅛ inch margins. It uses more sheets if needed. It never scales a part to fit.
* Use **Add scores** and select a piece, then its interior grid edges. Yellow marks are optional export choices per saved revision while that project is open. They do not change occupancy or create revisions. Reopening starts with no scores. The kit includes the exact exported layout and marks.
* Choose **Select** on a design cell to see the assembly ID for its connected piece. Layer numbers start at 0. Piece numbers start at 1 in each layer, in row order from the front left. IDs are meaningful within one revision. An edit that splits, joins or reorders components may renumber them.
* **Preview PDF & placement list** opens the signed plan in the workshop. Jump between the placement list, sheet maps, paper templates and assembly order. Every PDF groups exact copies by their outline, holes and scores, even at different grid positions. Each copy has its own ID, layer, upper-left bounding corner in grid cells, template and laser sheet. The reference drawings use red for cuts, yellow for scores and black for IDs. Actual-size cutting templates stay free of marks so they can be reused.
* **Black labels in .ai files** starts checked when opening a project. It controls all single-sheet and kit AI files in this open project. Clear it to omit the black layer. The PDF keeps its placement list and sheet maps either way. This choice never saves or changes a model. Every kit records the selection in `laser/layout.json`. A label path in that file is used for the reference map even when the black AI layer is off.
* Black IDs such as `L3-P2` use 0.15 mm open strokes on the separate **Assembly Labels** layer. Each is a set of editable paths, with no font dependency. Narrow pieces can use two lines or vertical text. Labels fit inside continuous material clear of holes and score lines, preferably under the next layer. Small labels may require zoom. Black is a proposed marking convention. Confirm the layer and material with the lab before fabrication. Disable the layer if marking is unsupported. No laser power or speed is set by the app.
* **Approve** fixes the geometry and digest at that revision. Download one `.ai` per sheet or all sheets with **Complete kit**. The ZIP also contains the normalized model, manifest, instructions and actual-size paper plans. Repeated copies are already present in laser layouts. For paper, print the marked copy count and measure the 1-inch calibration square.
* The Rust adapter in `laser/` uses the parent's exact VectorCraft source pin to write editable Illustrator private data and the PDF print body. It preserves 0.001 mm hairlines beyond the default editing-stream rounding and reads back the layers and strokes. No launch of another app is required. The red cuts and optional yellow scores have no fills. The preview enlarges hairlines for legibility.
* Digital checks cannot certify the lab's Illustrator template, Epilog Dashboard, material response, kerf or structural stability. Review the scale and template with lab staff before using physical output.

## Local PDF reader

`webos/pdfjs` contains unchanged `build/pdf.min.mjs`, `build/pdf.worker.min.mjs` and the Apache 2.0 license from `pdfjs-dist@5.5.207` (npm integrity `sha512-WMqqw06w1vUt9ZfT0gOFhMf3wHsWhaCrxGrckGs5Cci6ybDW87IvPaOd2pnBwT6BJuP/CzXDZxjFgmSULLdsdw==`). The app loads the reader on demand, passes only its own signed PDF bytes to a local worker and destroys the worker and page canvas on close.
