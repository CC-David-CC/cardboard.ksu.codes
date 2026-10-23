# Stable local HTTP contract

Responses use JSON unless PDF/ZIP specified. The origin is always local; local session authentication is required for private projects in v0.2 and the server **must bind to 127.0.0.1 by default**, never expose a network listener without explicit operator configuration. Origin protections: reject writes with clearly foreign Origin and do not configure permissive CORS. Same-origin JS only.

`GET /api/health` → 200 `{ "status": "ok" }`.

`POST /api/projects` with a complete document object as body (tile_size_um must be at least 6350) (including `layers`, which may be `{}`) → 201 project envelope:
```
{
  "id": "<server UUID hex>",
  "revision": 1,
  "document": { ... normalized document ... },
  "approved_revision": null,
  "approved_sha256": null
}
```

`GET /api/projects/{id}` → same envelope, 404 for missing ID.

`PUT /api/projects/{id}` with `{ "expected_revision": 1, "document": { ... } }` → 200 same envelope, `revision=2`. Conflict: 409 with error explaining expected and actual. Invalid document: 422; old persisted project is not modified.

`POST /api/projects/{id}/approve` with `{ "expected_revision": <current> }` → 200 same envelope with `approved_revision=current`, `approved_sha256=<lowercase 64-digit sha256>` and immutable snapshot. Stale revision 409. Reapprove same source revision is idempotent and returns the same digest.

`GET /api/projects/{id}/manifest.json?version=draft|approved` (default draft) → 200:
```
{
  "source_revision": 2,
  "source_sha256": "<sha256 of canonical normalized document>",
  "total_tiles": 8,
  "bounding_height_um": 303000,
  "footprint_width_um": 304800,
  "footprint_depth_um": 304800,
  "tile_size_um": 12700,
  "thickness_um": 3000,
  "by_layer": { "0": 4, "5": 1, "20": 2, "100": 1 }
}
```
`version=approved` without any approved snapshot returns 409. Other versions return 422. The digest algorithm: normalized document JSON with UTF-8, sorted keys, compact separators (`(',', ':')`), `ensure_ascii=False`, SHA-256 over bytes. Same algorithm for draft and approved.

`GET /api/projects/{id}/plans.pdf?version=draft|approved` (default draft) → 200 `application/pdf`; always a real PDF with the exact selected version.

`GET /api/projects/{id}/bundle.zip?version=draft|approved` (default draft) → 200 `application/zip`; members exactly `project.json`, `manifest.json`, `plans.pdf`, `README.txt`. JSON corresponds to source revision, PDF corresponds to same manifest. README identifies revision and recommended print scale.

Other requirements:
- For approved exports after a draft edit, use the immutable prior approved snapshot, never the edited draft.
- All response paths/path parameters are local and safe; no project ID path traversal.
- `GET /` returns new-project UI. `GET /projects/{id}` returns the actual editor. Browser can deep-link with `?view=iso|front|back|left|right|top|bottom&layer=<nonnegative int>&mode=all|single|through|exploded` (invalid values fall back safely, do not alter document). Do not require a server-side page per project: JS may load by `GET /api/projects/{id}`.
- `POST`/`PUT` failures return non-2xx; never return 200 with `success:false` for an invalid project.
- Must serve every CSS, JS, font if used and all Three.js dependencies from localhost. No external fetch/XHR/image/script/style/font runtime network requests.


## Derived connected-piece fabrication

Manifests additionally include `fabrication: "connected-layer-pieces-v1"`, `total_pieces`, `by_layer_pieces`, and `pieces`. Each piece has a stable `id` such as L0-P1, integer `layer`, `cell_count`, `bounds_cells: [minX,minY,maxXExclusive,maxYExclusive]`, `hole_count`, and `contours` as closed integer-grid vertex loops (last-to-first implicit). Positive signed-area loops are exterior boundaries in document XY; negative loops are holes. `total_tiles` and `by_layer` remain builder-cell counts. All values are derived from the selected draft or approved occupancy; no polygons are persisted. PDF and ZIP export continuous piece outlines, not individual cell squares.


## Local account and gallery revision

All project endpoints require the `studio_session` cookie, return 401 when
logged out and 404 for another user's project. Same-origin writes are enforced;
API responses are `Cache-Control: no-store`. Existing document/envelope,
revision-conflict and immutable-approval contracts remain unchanged.

- POST `/api/auth/signup` with exactly `{username,password}`: 201 and public
  `{id,username}`; sets a seven-day HttpOnly SameSite=Lax session. No email.
- POST `/api/auth/login`: same body, 200 plus a fresh session; bad credentials
  401, throttled attempts 429. Username uniqueness/login are case-insensitive.
- POST `/api/auth/logout`: revokes and deletes the session cookie, returns 200.
- GET `/api/auth/me`: `{user:{id,username}}` or `{user:null}`.
- GET `/api/projects`: current owner's projects, most recently edited first,
  including id, revision, document, approved_revision and Unix updated_at.
- GET `/api/examples`: public curated occupancy documents with id/category/
  description. No private user content is published.
- POST `/api/examples/{id}/copy`: authenticated, 201; fresh private project ID,
  revision 1, no approval. Templates remain unchanged.

Page routes: `/` examples, `/signup`, `/login`, `/new` creation,
`/my-projects` private isometric gallery, `/projects/{id}` editor.
SQLite database: `CARDBOARD_DATA_DIR/studio.sqlite3`; WAL, foreign keys,
short write transactions and revision checks. Users, sessions (token hashes),
Argon2id password hashes, projects, approvals and login limits persist locally.


## Repeated-layer print templates (user-directed)

Derived manifests additionally expose `cut_template_format: "identical-layer-patterns-v1"`, `total_cut_templates`, and `cut_templates`. Each template has stable `id` T01..., integer `layers`, `copies`, `representative_layer`, `cell_count_per_copy`, `pieces_per_copy`, `bounds_cells`, and `physical_piece_ids`. Exact XY occupancy is grouped ignoring Z only; translated or rotated patterns remain distinct. All physical `pieces`, `total_pieces`, per-layer quantities and source digests remain unchanged. A template prints once, labeled with all applicable levels and the number of copies required.
