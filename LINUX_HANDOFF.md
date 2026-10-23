# Linux production handoff

Cardboard Studio is hosted on **box-webhost** at **https://cardboard.ksu.codes**.
Linux is the sole runtime target. Windows was a temporary development host; its
localhost server has been stopped. Existing accounts and projects were preserved
through a private SQLite backup transfer.

## Source and runtime

- Source repository: `dflanag3@box-git:/srv/data/git/cardboard.ksu.codes.git`, main.
- Linux checkout: `/home/dflanag3/webhost-sites/sites/cardboard.ksu.codes`.
- Active release: `/srv/webapps/cardboard.ksu.codes/current`.
- Service: `web-cardboard-ksu-codes.service`, user `site-cardboard-ksu-codes`.
- Backend: `127.0.0.1:8019`; Caddy supplies public HTTPS and HTTP redirects.
- Authoritative data: `/var/lib/cardboard-studio/studio.sqlite3`.
- User preview cache: `/var/lib/cardboard-studio/previews/`.

The complete map, private backup locations and deployment commands are in
[deploy/STORAGE.md](deploy/STORAGE.md), committed to the box-git repository.
Accounts, sessions, saved projects and generated caches are excluded from Git.
Never restore the old Windows snapshot over current production data.

## Linux proof

`.lab/reports/20261023T041133Z/receipt.json`: PASS, **44 independent acceptance +
39 production tests**, zero failures/errors/skips; all extended checks passed.
This includes writable-storage health regression and real-time 30-second autosave,
editing debounce, in-flight edit preservation and clean-countdown checks.
Actual production browser/HTTPS/PDF and restart-persistence evidence is under
`.lab/reports/linux-public-launch/`. Earlier Windows reports are historical.

Reproduce isolated validation on Linux with a fresh environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r acceptance/requirements-test.txt
python -m playwright install --with-deps chromium
python tools/selfcheck.py
python tools/verify.py
```

Production uses the minimal fully pinned `requirements.lock.txt`. Do not upgrade
its versions incidentally or transfer Windows virtual environments/browser caches.
No Docker, Node runtime, API key or separate SQLite daemon is needed.

## Operate and update

Use the existing managed box-webhost controller as recorded in deploy/STORAGE.md.
Pull source only after reconciling dirty/divergent working trees. Deployment
builds a fresh immutable release, checks it with an isolated temporary database,
and restarts only this site. Code upgrades/rollbacks retain production SQLite.
Do not rerun initial activation or edit generated live Caddy/unit files directly.

`/api/health` opens and completes an empty SQLite write transaction: healthy
storage returns 200; an unwritable database returns 503. It changes no design.
Use the site runtime UID for online SQLite maintenance. Explicitly close every
transfer/check connection before service startup so WAL/SHM files cannot be left
owned by root. Never copy only the main database while writers are active; use
SQLite's backup API or stop the service and copy all sidecars with the database.

Backups captured during deployment are private local snapshots, not automatic
or off-host protection. Keep credentials and database snapshots outside source,
public assets, Git, downloadable ZIPs and validation artifacts.
