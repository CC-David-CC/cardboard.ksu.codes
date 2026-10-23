# Codex workspace instructions — Cardboard Studio

This is a **BUILD AND PROVE** assignment. The final result must be a working local web application, not a mockup, plan, generated screenshots, or report-only submission.

Read `CODEX_TASK.md` first, then `docs/*.md` and the independent `acceptance/` suite.

## Product invariant
The sole authoritative design state is a set of occupied integer coordinates `(x, y, z)` plus the project-wide square builder-cell side and cardboard thickness. Edge-connected cells on each layer form one continuous physical cut piece; derive its exterior and hole outlines without persisting alternate geometry. Floating pieces and disconnected islands are valid. No supports, 3D unions, mesh-slicing, physics, AI, or auto-fixes. See `CONTRACT_REVISION.md` for the user-directed correction to the original tile-per-cut rule.

## Scope and technology
- Python 3.11+ / FastAPI / local SQLite transactional storage.
- Plain HTML/CSS/modern JavaScript, Three.js (vendored locally), accessible controls, no frontend build tooling needed at runtime.
- Playwright Python + Chromium in real browser; ReportLab for PDF creation; PyMuPDF for independent PDF verification.
- Entire running application works with network disabled after dependency/vendor installation.
- Keep changes inside this workspace; use a local project-data directory for tests; never rely on user credentials or external AI services.

## Discipline
- Tests, fixtures and contracts under `acceptance/` and `docs/` are independent acceptance criteria: DO NOT weaken, delete or skip to make the app pass. The user explicitly authorized correcting the original tile-per-cut criteria to the connected-piece intent, as recorded in `CONTRACT_REVISION.md`. Other criteria remain in force.
- If a genuine contract defect is found, document the contradiction with a reproducer in `BLOCKERS.md`, and propose the smallest principled correction. Do not silently change the acceptance test.
- Write production unit tests as well as passing the independent suite.
- Exercise the app in a real browser, examine captures from **multiple camera angles**, and inspect PDF renders at actual output scale.
- Prefer one state model, one geometry traversal shared by render/export, and no parallel agent-specific implementation.
- Do not report success if you have not run the browser and PDF checks successfully.

## Completion deliverables
`app/` (working source), `requirements.txt`, `README.md` (run/use/test instructions), passing tests, and `.lab/reports/<run>/` including receipt.json, build logs, at least eight PNG screenshots, exported plans.pdf, sample approved bundle.zip, and visual-review.md with inspection findings. Human screenshots must be from actual application renderings. Report residual limitations explicitly.

## Allowed work
Install declared dependencies; vendor official Three.js release modules with license; run tests; create/edit files inside workspace; launch localhost server and Chromium; generate PDFs and evidence. Do not require Docker, cloud hosting, Node application runtime, API keys, or a service account.

## User-directed accounts and gallery revision (2026-10-22)

The user requested local username/password signup, login/logout without email, private project libraries with real isometric previews, a public curated examples home page, SQLite persistence for about ten concurrent users, and default cycling of Isometric and Top only. This explicitly supersedes anonymous JSON storage and the original no-accounts restriction. The user authorized deleting the prior test projects. Acceptance geometry/PDF/approval criteria remain intact; authentication fixtures and creation routes are adapted and nine account/gallery/concurrency acceptance cases are added. See CONTRACT_REVISION.md.

Latest user direction: default footprint is 8 x 10 inches; calibration has a separate page; the default viewer shows Isometric/Front/Right simultaneously. Cycling is removed. The optional large explorer supports real fullscreen and Z/C turning in addition to WASD and Q/E. See CONTRACT_REVISION.md for the explicit contract revision.

## Linux handoff (latest user direction)

Linux is the target platform going forward. Read `LINUX_HANDOFF.md` before setup
or continuing development. Preserve the transferred SQLite accounts/projects;
create a fresh Linux virtual environment and install Linux Chromium rather than
copying Windows runtimes. Prior Windows proof is historical, not a Linux pass.
Run the unchanged independent suite and complete browser/PDF checks on Linux
before claiming platform validation. The user requested the Windows server be
stopped; do not restart it unless subsequently requested.

## Linux production hosting (latest direction)

The sole target is now Linux hosting at cardboard.ksu.codes on box-webhost; Windows was temporary. Keep the Windows localhost server stopped. Use the box-git source repository and the managed box-webhost deployment controller. Persistent accounts/projects/previews live outside releases at /var/lib/cardboard-studio; do not put them in Git or overwrite them during app updates. See deploy/STORAGE.md for the complete storage map and deployment workflow. Linux proof is .lab/reports/20261023T034240Z: 44 acceptance + 38 production, no failures/errors/skips, extended checks PASS. Preserve the original independent criteria.
