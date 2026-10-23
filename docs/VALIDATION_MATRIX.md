# Independent acceptance / evidence matrix

The bundled tests are deliberately black-box. They import no production `app` code. Their implementation is not the desired application; they are an independent observable contract.

## Core model and API
- Valid examples: floating gap (including z=100), asymmetric real-3D camera witness, repeated pattern, empty project.
- Invalid examples: XY out of bounds, top >304800 µm, duplicate cell, boolean masquerading as integer coordinate, noncanonical layer key, unexpected schema field.
- Save/get invariants; optimistic conflict response 409; unchanged on bad writes.
- Manifest known counts, exact integer physical dimensions and SHA-256 canonical JSON.
- Approved snapshot immutable after subsequent draft edits; no approved exports before approval; stale approvals rejected.
- Editor minimum tile side 0.25 inches; no artificial **layer** cap: one-micrometer-thick project with a tile at z=304799 accepted; z=304800 rejected.
- Foreign Origin rejects write; bad project IDs cannot escape local storage.

## Human journey and browser
- Landing creates project through real HTML controls (not synthetic REST shortcut).
- A person can click/erase, undo/redo, drag paint, edit sparse z=7, save/reload.
- A focused accessible cell responds to Enter; layer duplicate copies actual occupancy.
- Actual Chromium WebGL viewer signals a completed render frame; canvas output changes significantly between TOP and FRONT on an asymmetric fixture.
- Front/back/left/right/top/bottom/iso cameras, orbit/fly mode selection, actual movement for fly control.
- Responsive 900×800 has no horizontal document overflow.
- Deep link selects exact layer and camera without changing document.
- No external runtime requests or JavaScript page errors.

## Print/approval
- PDF is real vector PDF, US Letter media boxes, cut/assembly page separation and 100% print instruction.
- Half-inch builder cells correspond to 36 pt. Connected pieces contain only exact exterior/hole outlines; the 72 pt calibration square stays separate. No internal grid cut lines.
- Known sparse design has 8 builder cells forming 4 physical cut pieces, including one six-edge L outline; layer markers 0,5,20,100 and air gaps are preserved.
- Dense 24 x 24 (576 cell) layer is one 12-inch square on four registered paper sections. Reconstructed exterior perimeter is 48 inches, with zero internal cuts.
- Approved PDF bytes are deterministic and frozen when draft changes.
- Approved bundle ZIP's project, manifest, PDF and README are mutually consistent.
- Full human browser journey: create → paint base → paint floating layer 100 → save → approve → download actual PDF and ZIP → inspect contents → modify draft → prove approval remains frozen → reload.

## Visual review by Codex (requires human-style observation, not only test assertions)
Inspect `.lab/reports/<run>/contact-sheet.png` and individual screenshots. At minimum report what is visible in each direction: top, front, side, iso, exploded; verify that high isolated pieces are visible and no fabricated supports appear; check that the canvas is real, visually legible, not clipped or just a placeholder. Examine `.lab/reports/<run>/pdf-pages/` at 2× scale and inspect the actual first cut and assembly pages. The automated suite catches numerical violations; visual inspection catches bad layout, overlap, occlusion and unappealing design.

In `.lab/reports/<run>/visual-review.md`, write actual observations (what was inspected, exact filenames, pass/fail and any changes made). Do not merely claim "looks good". For any visual defect, fix it and capture again. Include any supported known limitations. Final Codex response must link paths to these artifacts and identify what was actually verified.

## Run receipt
`python tools/verify.py` must exit 0 and write `receipt.json` with `status: PASS`, `tests: {tests:44, failures:0, errors:0, skipped:0}` (or greater count if approved additive acceptance tests are introduced outside the protected suite), all required screenshots, `plans.pdf`, `approved-bundle.zip`, and contact sheet. A missing app or skipped browser tests must exit nonzero and show an honest FAIL receipt.

- New-project 8 x 10-inch dimensions, Through/Fly defaults, two-layer stacking, simultaneous Isometric/Front/Right rendering, Z/C rotation and actual browser fullscreen.

- Direct second-click removal, Undo/Redo inside the layout panel, no Save project button, local autosave and preservation of edits while a save response is delayed. Cycling is removed; the tiled views stay fixed.


- Public examples with no user data disclosure; anonymous API rejection.
- Username/password signup, login, logout/revocation, owner-only reads, edits,
  approvals and exports; private copies of curated examples.
- Ten simultaneous users, 50 successful revision-checked updates, approvals,
  logout/login and reload with zero errors.
- Real Chromium home previews, signup/login errors, personal shelf, reopening,
  all three examples approved and downloaded as real PDF-containing ZIP files.
- US Letter media boxes, piece inventories, 1-inch calibration, and SHA-256
  consistency checked independently for all three example exports.

Latest user direction: default footprint is 8 x 10 inches; calibration has a separate page; the default viewer shows Isometric/Front/Right simultaneously. Cycling is removed. The optional large explorer supports real fullscreen and Z/C turning in addition to WASD and Q/E. See CONTRACT_REVISION.md for the explicit contract revision.

- 100 identical layers containing a ring and island share one template labeled
  levels 0-99 / Print 100 copies. A shifted layer is a second template. All 909
  cells and 202 physical pieces remain present; independent PDF edges reconstruct
  every physical level and preserve the hole. Large repeated patterns retain
  full-size poster sections with a copy quantity on every section.
