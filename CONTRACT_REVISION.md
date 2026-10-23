# Connected layer pieces - user-directed contract correction

The user clarified that tiling is only for building: all edge-connected occupied
cells on a layer become one solid cut piece. They then explicitly instructed:
"change the original tests" because the original one-square-per-cut intent was
wrong. This revision supersedes that fabrication rule. There is no legacy tile
cut mode and no test-only behavior.

## Corrected physical interpretation

- Stored geometry remains occupied integer `(x,y,z)` cells and material units.
- Each four-neighbor / edge-connected component at one Z is one cardboard piece.
- Shared interior edges are never cut or shown as seams in the finished 3D view.
- Holes are real holes with interior cut outlines. Corner-only contact does not
  create a material bridge. Different layers are never merged together.
- Components and contours are deterministic derived values, never another
  persisted design representation. Floating pieces and air gaps remain valid.
- Cut sheets contain exact full-size boundary paths. Large components use
  registered 1:1 paper sections joined before cutting one cardboard piece.
- Manifests retain `total_tiles` / `by_layer` as builder-cell counts and add
  `total_pieces`, `by_layer_pieces`, `fabrication`, and derived piece contours.

## Test and document changes

The original 32-test acceptance suite remains black-box, with one additive
viewer-default/cycling test (33 tests total). The three obsolete print
assertions are replaced with stronger checks for exact L-shaped exterior edges,
no interior grid cuts, holes, corner contact, layer separation, browser PDF/ZIP
downloads, and reconstruction of the full 12-inch poster perimeter. Existing
revision, bounds, offline, accessibility and browser checks remain active.
Fixtures retain their original occupied coordinates and tile arithmetic; valid
fixtures additionally declare the expected physical piece count.

`acceptance/INTEGRITY.json` is intentionally updated to identify the corrected
contracts. The original integrity registry is retained under
`.lab/contract-history/original-INTEGRITY.json`; the original `SHA256SUMS.txt`
remains a historical handoff record. Changed source docs and README describe
the new fabrication semantics. This is an explicit user-directed specification
change, not silently weakening acceptance to hide a defect.

## Known fixture facts under the corrected interpretation

| Fixture | Builder cells | Physical cut pieces |
| --- | ---: | ---: |
| Floating Envelope | 8 | 4 |
| Asymmetric Camera Witness | 103 | 6 |
| Repeated Pattern | 18 | 3 |
| Empty Study | 0 | 0 |

A dense 24 x 24 layer is one 12 x 12-inch piece. Its four Letter paper sections
contain only the exterior boundary; the internal builder-grid divisions are not cut.

## Viewer and sheet defaults requested in the follow-up

New projects use 8.5 x 11-inch cardboard (17 x 22 half-inch cells). Through mode
and Fly navigation are default. An unparameterized saved-project URL selects the
highest occupied layer, showing the whole stack through that layer; explicit URL
view/layer/mode/nav overrides are respected. Consecutive Z layers sit directly
on the previous layer at the exact cardboard thickness; intentional gaps remain
valid. Cycle views makes the seven presets independent toggles and visits the
selected views every second, in the displayed order. No selection pauses
cycling; disabling the checkbox stops the timer and restores normal presets.

## Direct editing and automatic persistence

Cycling starts enabled and advances every 1000 ms. A second click on an occupied
cell removes it; a drag uses the starting cell to choose paint versus erase for
the whole gesture. Enter/Space also toggle. Undo/Redo are inside the layout
editor, and there is no Save project button. Changes automatically write to
local JSON after a short pause, preserving edits made while a request is in
flight. Approval/export wait for pending saves. The UI reports persistence status
and keeps unsaved edits on failures. No external database is involved.

## Local accounts, gallery and SQLite (user-directed, 2026-10-22)

The user explicitly requested signup by username/password (no email), login,
logout, a private past-project library with isometric previews, a public example
home page, and SQLite sized for approximately ten simultaneous users. They also
requested Isometric and Top as the only default cycle selections and authorized
deleting the old anonymous test projects. This supersedes the handoff's JSON
storage and no-account criteria. No external service, credential or AI is used.

The existing 33 cases retain geometry, bounds, PDF, ZIP, offline, approval and
browser checks. Their clients now authenticate; project-creation journeys use
/new, and view-default assertions match the requested two angles. Nine added
black-box cases prove public examples, anonymous rejection, login/logout cookie
revocation, case-insensitive usernames, four private read/export endpoints,
private writes, independent example copies, ten concurrent users with 50 saves,
and the real Chromium signup/library/login/three-example PDF/ZIP journey.
The integrity registry records these explicit changes, not a bypass or skip.

## Simultaneous viewer and printable footprint (latest user direction)

The user replaced cycling with simultaneous Isometric, Front and Right views,
removed controls beneath the default viewer, and requested a larger optional
fullscreen explorer with WASD, Q/E elevation and Z/C yaw. The large explorer keeps
inspection presets and visibility tools in its top toolbar. The old cycle test
is replaced by an equally real three-viewport pixel/fullscreen/Z-C/reload check.

The user also reduced the default footprint to 8 x 10 inches (16 x 20 half-inch
cells) because the previous Letter-sized design did not print conveniently.
The prior 7 x 6-inch cut window unnecessarily split default-sized pieces. The
new PDF has a separate calibration/instruction page and an exact 8 x 10-inch
cut window on Letter, with 0.25-inch side and 0.5-inch vertical margins. Custom
12-inch pieces still use joined paper sections, now 8 x 10 inches each. Tests
retain exact source perimeters, holes and no internal cuts, with updated page
origins and poster offsets. An added acceptance case independently proves an
8 x 10-inch solid piece is one 576 x 720-point cut rectangle, on one cut page.
The suite now has 43 cases, including every unchanged geometry/approval criterion.


## Identical-layer cutting templates (latest user direction, 2026-10-22)

The user explicitly requested that layers identical except for height get one
printed template with a level list and copy quantity, rather than a separate cut
page at every Z. Each unique whole-layer XY pattern now shares a full-size cut
sheet (or registered sections for an oversized custom pattern). All islands and
holes retain their relative positions. Translation and rotation are not deduped.
Inclusive ranges such as 0-99 list consecutive levels compactly; sparse levels
are enumerated. Very long lists use the complete explicit assembly index.
Physical piece counts still include every layer and every disconnected piece.

The earlier one-physical-piece-per-page layout was a contract conflict with this
request. The existing ring PDF case now checks both the ring and its disconnected
corner piece on the same layer template, preserving exact eight-edge hole checks.
The independent all-example checker now reconstructs every physical layer from
unique PDF templates multiplied by their printed quantities; it still compares
ALL exterior/hole edges to raw occupancy at exact scale. An additive 44th case
proves 100 identical ring-plus-island layers and a shifted layer produce only two
cut templates, labeled 100 copies and 1 copy, while retaining all 909 cells and
202 physical pieces. Fixtures, geometry counts, approval and offline criteria
are unchanged. The integrity registry records these explicit contract changes.

## Public catalog and personal shelf removal (2026-10-22)
The user explicitly directed all users' projects to appear in a public paginated catalog, attributed as PROJECTNAME by USERNAME. Application-owned examples are credited to Cardboard Studio. Catalog copying requires login; editing and exports remain owner-only. A confirmed Delete X removes a project from its owner's My projects view without destroying geometry or approvals; it remains in the public catalog. Existing API ownership checks remain in force.

The user further requested public browsing with signup offers for editing and printable plans, separate starter/user sections, starter-first home content and Start from scratch last, with no 8 x 10 hero graphic. Sky Islands playground and Suspended Courtyard replace the arch/pavilion geometries. Legacy example IDs remain stable for saved links and acceptance API compatibility. Sparse starter layers intentionally demonstrate floating pieces.

User creation gallery previews now use persisted PNG snapshots derived from authoritative occupancy. Saved document hashes identify cached files; edits generate new previews. Existing documents are rendered once on first request. Catalog/Explore/My projects do not create WebGL contexts. Explorer Fly and Orbit accept two-finger pan and pinch; touch cancellation and multitouch never select cells.

## Delayed autosave (user direction, 2026-10-23)

The user explicitly replaced fast autosave with a visible 30-second countdown.
Background saves occur at most every 30 seconds and wait until there is no active
drawing stroke and editing has paused for two seconds. Edits during a pending
request remain dirty and wait a full interval before another background save.
After saving, a fresh countdown checks for changes; if none exist at zero, the
editor stays Saved until another edit. Explicit Ctrl+S, approval, draft download,
internal navigation and logout still flush pending edits immediately.

The former 5/12-second acceptance save waits contradict the requested 30-second
delay. Only those save-status waits are increased to 45 seconds; assertions,
fixtures, geometry, account isolation and approval checks remain unchanged.
The prior integrity registry is archived in
`.lab/contract-history/autosave-before-20261023-INTEGRITY.json`; the registry now
records the three changed browser test files. Extended save-race checks likewise
allow the real interval. No runtime test shortcuts or accelerated timers are used.
