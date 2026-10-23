# Fabrication, PDFs and validation

## Fabrication requirements
Use US Letter 612×792 pt PDF pages (1 pt = 1/72 in). Use a real Python PDF engine such as ReportLab. Output for an unchanged selected revision must be byte-deterministic across requests (e.g. ReportLab invariant metadata mode), not vary due to PDF creation timestamps. Page types should be clearly labeled `CUT SHEET` and `ASSEMBLY`. A separate overview page is allowed. Cut sheets contain one continuous outline per edge-connected piece on each layer, with additional closed outlines for holes. Builder grid divisions are never cut. Corner-only contacts and separate layers remain separate pieces. Outline coordinates are exact multiples of `(tile_size_um / 25400) * 72` points. Solid dark-green strokes (RGB 0.12, 0.28, 0.23) identify fabrication paths; black calibration and gray registration marks are not cuts. A physically 1-inch-square calibration box of 72×72pt appears on the separate PRINT CHECK page. A visible `Print at 100% / Actual Size; disable Fit to Page` instruction and project revision appear.

Group exact identical XY layer patterns, ignoring only Z. Print one full-layer template per unique pattern, retaining the relative positions of all disconnected pieces and holes. Do not rotate or translate layers to force a match. Label each sheet with its template ID, inclusive layer indices/ranges, revision, actual dimensions, and `Print N copies` (one copy for each listed layer). Physical inventory still counts every piece on every layer. Extremely long sparse index lists may point to the complete explicit assembly index, without shrinking the cutting geometry.

Oversized layer patterns use 8 x 10-inch registered paper sections at 1:1 scale, preserving only real exterior/hole edges. Print each section N times. Never add cut lines along paper joins. Label section row/column and page index. The exact cut window is PDF x=18..594, y=36..756 points (8 x 10 inches). Keep labels above/below it; calibration lives on its own page. Join paper sections before cutting cardboard.

Each nonempty layer has a plan (or is represented by a repeated-pattern grouping with **explicit list of every Z index** and repetition quantity). All absent Z layers between nonempty layers are physically meaningful air gaps; assembly plan and overview must identify transitions/gaps, not silently imply continuous stack. Assembly drawings can be scaled to fit paper and must clearly say `NOT TO SCALE`. Note in the instructions that unsupported placements require human-provided support/fixture/connection and this tool does not guarantee physical stability; **do not** add geometrical supports.

No material thickness compensation, kerf adjustment or shrinkage in v0.1. If desired, warn about printer calibration and real cardboard thickness tolerances, without changing the exact model.

## Independent acceptance
Use Python `pytest` suite under `acceptance/tests`. It is a black-box consumer of local server/browser; don't import app internals there. Use PyMuPDF (`fitz`) to test PDF MediaBox, text, exact piece boundary segments, dimensions, holes, and absence of internal builder-grid cuts in cut-sheet pages. Browser validation uses actual Chromium & WebGL. Save representative PDF page images at 150–200 DPI and inspect them visually for clipping/overlaps; use `page.get_pixmap(matrix=fitz.Matrix(2,2))` to render.

The manifest must be independently compared with fixture's known expected totals and layer keys. Save+reload must preserve missing-air-gap layers and high-Z floating objects. Exactly one approved snapshot digest must remain identical after modifying the draft; revised PDF must reflect draft and approved PDF must reflect frozen revision. ZIP's document/manifest/PDF must correspond to same revision.

## Independent render evidence
Use an asymmetric geometry (one taller tower, an offset unsupported island, and a disconnected tile high above). Screenshot ISO, FRONT, SIDE, TOP, EXPLODED, and UI edit. After applying preset, wait until render status is Ready and render version advances. Verify actual pixels are nonblank and that FRONT and TOP vary visibly for this asymmetric design. Detect JS runtime page errors and any external web requests; fail if present. For cross-platform screenshots, do not demand pixel-identical hashes across GPUs. Instead verify correctness against known geometry and inspect image captures in agent loop.

## Non-goals / honest limits
This validates software geometry and printed dimensions, not that unsupported tiles can be assembled without wire, fixtures or other materials, nor that a specific printer mechanically reproduces the drawing at exactly 100% scale. The 1-inch calibration box is how humans check their printer. Do not claim structural/fabrication reliability beyond these bounds.

## Test registry
See `docs/VALIDATION_MATRIX.md` for exact automated and visual gates. The visual review must be saved as a Markdown artifact, not just stated conversationally.

Latest user direction: default footprint is 8 x 10 inches; calibration has a separate page; the default viewer shows Isometric/Front/Right simultaneously. Cycling is removed. The optional large explorer supports real fullscreen and Z/C turning in addition to WASD and Q/E. See CONTRACT_REVISION.md for the explicit contract revision.
