# README screenshot provenance

Captured on 2026-11-08 from the actual local Cardboard Studio application with
`tools/capture_readme.py`, Playwright Chromium, and a disposable SQLite database.
Only built-in example designs and the synthetic StudioDemo account were used.
No production data or live user project was accessed for these captures.

- `gallery.png`: three fully rendered built-in previews; no user creations.
- `workbench.png`: complete house at layer 58, with the editable grid and
  simultaneous Isometric / Front / Right views.
- `explorer.png`: shaded isometric house with visible doorway, windows, and roof.
- `exploded.png`: separated layers and holes; no fabricated support geometry.
- `top.png`, `front.png`, `right.png`: distinct silhouettes from real camera views.
- `cut-sheet.png`: rendered US Letter PDF page, exterior contour and copy count.

Browser capture observed no JavaScript page errors and no external requests.
The example generated a 28-page PDF; all pages measured 612 x 792 points.
Visual review found the grid and controls legible, house views nonblank, explorer
and exploded stack within their canvases, and the cut contour clear of its labels.

The screenshots are screen previews. A printed PDF must be checked using the
calibration square before fabrication.
