# Physical model contract

## Units and axes
All measurements are positive integer **micrometers**. The maximum inclusive physical envelope along X, Y and Z is **304800 µm** (12 inches exactly, as used by this application). The tile side in XY is `tile_size_um` and vertical thickness is `thickness_um`. Tile at `(x,y,z)` occupies:

- X `[x*tile_size_um, (x+1)*tile_size_um]`
- Y `[y*tile_size_um, (y+1)*tile_size_um]`
- Z `[z*thickness_um, (z+1)*thickness_um]`

`x`, `y`, `z` are nonnegative integers (booleans are not valid ints). Y means **depth/row**; grid row 0 is the front/top row of the 2D editor. Z is height/layer, counting from 0. Three.js world Y is physical Z and Three.js world Z is physical Y; document this single mapping in code. Half-tile centers must be used consistently. Geometry may be centered for camera display without changing world semantics.

## Document JSON
```
{
  "name": "Cottage Study",
  "tile_size_um": 12700,
  "thickness_um": 3000,
  "width_cells": 24,
  "depth_cells": 24,
  "layers": {
    "0": [[2,2], [2,3], [3,2]],
    "8": [[10,10]]
  }
}
```

- `width_cells` and `depth_cells` are positive integers. Each times `tile_size_um` must be ≤304800.
- `thickness_um` is any positive integer (test even extremely thin synthetic layers); `tile_size_um` is an integer **≥6350 µm (0.25 in)** and ≤304800 µm. The minimum is a deliberate v0.1 human-editor/fabrication granularity boundary: with a 12-inch footprint the interactive grid stays at most 48×48 cells. Frontend offers 0.25, 0.5, and 1.0-inch presets. Human thickness input is in millimeters (3.0 mm default), converted at the UI→document boundary to integer micrometers. Do not ask humans to type micrometers. Smaller squares require a future canvas/virtualized editor and are out of v0.1 scope.
- `layers` keys are canonical decimal strings for nonnegative integer Z (`"0"`, `"1"`, …; not `"01"`, `"+1"`, `"-1"`). For each occupied Z, `(z+1)*thickness_um` must be ≤304800.
- Layer values are arrays of unique `[x,y]` integer pairs with `0 ≤ x < width_cells`, `0 ≤ y < depth_cells`.
- Absent layers are empty. Empty arrays may be accepted but normalized away at save. Intermediate air gaps don't consume cardboard but remain physical heights. UI may navigate to empty layers.
- Duplicate coordinate within one layer, negative/noninteger/bool index, out-of-bounds cell, invalid unit, unknown field: **422**. No silent clipping or auto-support. Distinct coordinate order is normalized lexicographically `(y,x)` and layer order numerically for stable hash/export.
- `name`: required, length 1–100 after trimming, plain text only; JSON/schema restrict unexpected fields.
- Empty design is valid; has 0 tiles and 0 occupied height. Preview plans clearly state EMPTY; approval may be allowed without geometry.
- Occupancy is the builder representation. Each edge-connected component within a layer is one continuous physical cut piece. Remove all shared interior edges, preserve holes, and keep corner-only contacts and different layers separate. Derive contours; never persist polygons as alternate state. See `../CONTRACT_REVISION.md`.
- Highest occupied layer determines height `(max(z)+1)*thickness_um` even when intervening layers are absent.

## Derived quantities
`total_tiles` is sum of lengths of all layer arrays. `total_cardboard_area_um2` is `total_tiles * tile_size_um**2`. `bounding_height_um` is 0 for empty else `(max_occupied_z+1)*thickness_um`. `footprint_width_um = width_cells * tile_size_um`. `footprint_depth_um` similarly. `max_layers = 304800 // thickness_um`. Last valid occupied z = `max_layers - 1`.

## Physical non-assumptions
There is no gravity check or support check in v0.1. The unsupported item `layers["100"]:[[1,1]]` at 3 mm is valid with 101 occupied-index height; `layers["101"]:[[1,1]]` at 3 mm is invalid because top exceeds envelope. The application may display a nonblocking advisory about later assembly strategy but must not alter geometry or declare unsupported positions invalid.

## Revisions/approval
Every accepted draft PUT increments revision by 1; `expected_revision` must match current. Approval snapshots exact normalized document at a source revision, stores SHA-256 of canonical UTF-8 JSON, and is immutable. Editing approved project increments draft revision and leaves approved snapshot available for approved exports. `approved_revision` means most recent approved revision, not necessarily current draft revision. UI distinguishes approved-current and draft-after-approval.

## Persist safely
Per-project files beneath configured data directory; project IDs are server-assigned UUID hex and checked before filesystem access. Use write-temp, fsync as appropriate, and atomic `os.replace`. Do not persist generated meshes as state. Never accept arbitrary filesystem paths from API requests.
