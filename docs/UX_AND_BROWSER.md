# Human UX and browser automation interface

## Appearance
Create a polished, trustworthy workshop instrument, not an LLM dashboard. Warm off-white canvas, cardboard/craft-paper material colors, high contrast readable typography, restrained accents, spacious keyboard-accessible controls. Responsive at 1365×900 and 900×800; grid/camera remain usable without horizontal page overflow. Focus states visible. Label every field, button, and drawing context. Empty design gets helpful instructions instead of an error.

Default desktop layout: top toolbar (project name / draft-vs-approved / actions), left 2D tile grid and layer controls, right Three.js inspector with controls, bottom compact construction stats. Tabs or a resize split are acceptable if both 2D and 3D are readily available. Separate Print/Review view is acceptable. Warn before discarding unsaved local edits.

## Interaction
- 2D grid supports click-to-paint, drag-to-paint, erase tool, clear feedback, hover preview, undo/redo. Enter/Space on focused grid cell performs active tool. Grid indexes are stable, front/top row is y=0; x increases right.
- No Save project button. Automatically save edits via expected_revision after a short pause, preserving concurrent local edits; expose visible waiting/saving/saved/error status. Editable name, Undo/Redo inside the layout editor.
- Layers are integer z indices; navigate to any valid index including empty; prev/next, add layer (advance to an empty layer), duplicate current into next available valid layer, layer index input; selected blank layer need not be persisted as empty geometry. Do not fabricate support material on duplicate.
- Visual feedback of number of tiles on current layer, total tiles, max layers and physical envelope. Selected tile in one view highlights corresponding square in the other.
- Three.js: orbit, pan/zoom, fly movement and look; top/bottom/front/back/left/right/isometric camera controls; single/through/all/exploded layer visibility; near/far clipping should not hide valid floating tiles after framing. Use continuous component meshes, omit interior faces/grid seams, and map raycast triangles back to canonical builder cells for picking.
- Camera preset and selected layer may be encoded in query string for reproducible QA captures, never modify geometry. `render-status` visible status text changes to `Ready` only when WebGL canvas has rendered nonplaceholder model.
- Approval makes current saved revision immutable and visually distinct; after subsequent edits, label current design `Draft (approved rN preserved)`.
- A visible Review/Export area must offer draft preview and, once approved, directly visible approved PDF/ZIP download controls. Real download links, not inert controls. The protected browser tests click these controls without first opening a hidden dropdown.

## Required stable browser test hooks (do not make a separate test-only app)
`data-testid` attributes on real visible interactive components:

Landing: `new-project-name` input, `new-project-tile-size` select (values `6350`, `12700`, `25400`), `new-project-thickness` numeric input in **millimeters**, clearly labeled with 3.0 mm default and converted exactly to integer micrometers when creating project, `new-project-width` numeric input in cells, `new-project-depth` numeric input, `create-project` button.

Editor: `project-title` visible, `grid-editor` visible grid role container, grid cell button `cell-X-Y` (e.g. `cell-2-3`) with `aria-pressed` (`true` iff occupied) and human-readable `aria-label`; `tool-paint`, `tool-erase`, `undo`, `redo`, `save-status` (visible text `Saved` after response), `approve`, `layer-number` input, `layer-next`, `layer-previous`, `layer-duplicate`, `tile-total`, `approval-status`.

Viewer: `viewer-canvas` is actual WebGL `<canvas>` (not decorative screenshot); `render-status` includes text `Ready` once rendered; `view-iso`, `view-front`, `view-back`, `view-left`, `view-right`, `view-top`, `view-bottom`, `mode-orbit`, `mode-fly`, `layers-all`, `layers-single`, `layers-through`, `layers-exploded`; `viewer-camera` element has `data-view` matching currently selected preset; `viewer-canvas` also has `data-render-version` increasing after a completed redraw. Clicks on presets must change actual rendered camera, not only status text.

Review/export: `download-draft-pdf`, `download-approved-pdf`, `download-approved-bundle`; approval button is visible; project title and tile total visible.

## Screenshot contract
At standard 1365×900 viewport, actual application screenshots in `.lab/reports/<run>/screenshots/`:
- `01-landing.png`
- `02-edit-layer.png`
- `03-isometric.png`
- `04-top.png`
- `05-front.png`
- `06-side.png`
- `07-exploded.png`
- `08-approved.png`
All eight are mandatory for the acceptance receipt. Capture using Playwright on the real page. Agent must examine the images: verify grid legibility, actual nonblank shaded geometry, distinct asymmetric angle silhouettes, coherent UI, no off-screen panels, no clipped floating pieces, and visible review state. Provide a contact sheet too.


## Connected fabrication correction

The 2D builder displays grid cells. The finished 3D inspector displays continuous connected cardboard pieces with no cell seams. Cut-sheet outlines include only exterior boundaries and holes. The visible stats distinguish CUT PIECES (`piece-total`) from BUILDER CELLS (`tile-total`). Corner-only contact stays separate. See `../CONTRACT_REVISION.md`.


## Sheet, navigation and cycling defaults

The landing defaults are half-inch cells, width 17, depth 22: exactly 8.5 x 11 inches. Default visibility is Through, default camera navigation is Fly. With no explicit layer URL, open a saved project at its highest occupied layer so the whole stack is visible. Add/duplicate advances one thickness when the next layer is empty. Intentional gaps remain valid. `?nav=fly|orbit` overrides navigation.

The visible `cycle-views` checkbox enables independent selection of the seven camera preset buttons via `aria-pressed`. The initial cycle selection includes all seven presets. Visit selected presets every 1000 ms in iso/top/front/right/back/left/bottom order. Unchecking stops the timer; zero selected views pauses safely with a visible instruction. `cycle-status` describes the selection. Camera cycling changes only the view and never geometry or saved revisions.

Cycle views has been removed in favor of three simultaneous fixed views. The ordinary Draw tool toggles occupied cells off on a second click; a drag from an empty cell paints and a drag from a filled cell erases. Pointer clicks and keyboard clicks must each apply exactly one operation. Undo/Redo controls live inside the editor panel. Local SQLite autosave replaces manual saving. `?explore=on` opens the larger inspector; `explore=off` retains the tiled layout.


## Accounts and gallery (user-directed revision)

The home page shows three curated real 3D examples (house, arch, Future Shock),
not the blank-project form. Signup requires username and password only; no email
confirmation. Login/logout and My projects are reachable in the navigation.
My projects renders isometric previews from each private saved document; clicking
opens that project for continued editing. New project creation lives at /new.
Example copies receive separate private IDs. The default viewer simultaneously shows Isometric, Front and Right. The optional large explorer has a top toolbar, fullscreen, and Z/C turning.

Latest user direction: default footprint is 8 x 10 inches; calibration has a separate page; the default viewer shows Isometric/Front/Right simultaneously. Cycling is removed. The optional large explorer supports real fullscreen and Z/C turning in addition to WASD and Q/E. See CONTRACT_REVISION.md for the explicit contract revision.
