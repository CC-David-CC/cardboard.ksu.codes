> **Historical standalone installation.** The hosted workshop now uses shared WebOS accounts and PostgreSQL. Follow [the current hosting guide](EDITION.md). Keep the classic database and transfer procedures offline.

# Linux hosting and storage

The source of record is the private box-git repository:

`dflanag3@box-git:/srv/data/git/cardboard.ksu.codes.git` (branch `main`).

Git stores application code, dependency locks, contracts, tests, deployment
adapters and validation evidence. It deliberately excludes accounts, passwords,
sessions, project databases, generated user previews and virtual environments.

| Location | Host and path |
| --- | --- |
| Git bare repository | box-git: `/srv/data/git/cardboard.ksu.codes.git` |
| Editable Linux checkout | box-webhost: `/home/dflanag3/webhost-sites/sites/cardboard.ksu.codes` |
| Active application symlink | box-webhost: `/srv/webapps/cardboard.ksu.codes/current` |
| Immutable application releases | box-webhost: `/srv/webapps/cardboard.ksu.codes/releases/<release-id>` |
| Accounts, sessions, projects, approvals | box-webhost: `/var/lib/cardboard-studio/studio.sqlite3` |
| SQLite WAL and shared-memory files | Same directory: `studio.sqlite3-wal`, `studio.sqlite3-shm` |
| Cached user preview PNGs | box-webhost: `/var/lib/cardboard-studio/previews/<document-sha256>.png` |
| Initial private transfer snapshot | box-webhost: `/home/dflanag3/.local/share/cardboard-transfer/studio.sqlite3` |
| Private deployment/database backups | box-webhost: `/var/backups/webhost-sites/change-<timestamp>/` |
| Hosting manifest | box-webhost: `/home/dflanag3/webhost-sites/sites.toml` |
| Site service | `web-cardboard-ksu-codes.service` |
| Site runtime account | `site-cardboard-ksu-codes` |
| Site environment | box-webhost: `/etc/webapps/cardboard-ksu-codes.env` |
| Runtime logs | `journalctl -u web-cardboard-ksu-codes.service` |
| HTTPS access log | box-webhost: `/var/log/caddy/cardboard-ksu-codes.json` |
| Operator reports | box-webhost: `/home/dflanag3/webhost-sites/reports/private/cardboard-*.json` |

`CARDBOARD_DATA_DIR=/var/lib/cardboard-studio` is generated in the service unit.
The data directory is private to the runtime account (0700), separate from every
application release, and writable through the service's filesystem restriction.
Releases are owned by root and read-only to the application. SQLite comes with
Python; there is no separate database daemon. SQLite transactions, WAL and the
existing busy timeout are retained.

The initial SQLite database was transferred using SQLite's backup API after
stopping the temporary Windows server. The Linux copy passed `integrity_check`.
Never replace this database during application upgrades or rollbacks. Do not
copy only the main SQLite file while the service is writing; use SQLite's backup
API, or stop the service and copy the complete data directory with sidecars.
Run online SQLite maintenance as `site-cardboard-ksu-codes` so new WAL/SHM files
retain service ownership. Root transfer/check connections must be closed before
starting the service. `/api/health` probes an empty write transaction and returns
503 when project storage cannot be written.

Deployment backups are private local snapshots, not a scheduled/off-host backup
service. The initial transfer snapshot is historical; the database under
`/var/lib/cardboard-studio` becomes authoritative when public service starts.

## Managed deployment

The application binds to `127.0.0.1:8019`. Caddy serves
`https://cardboard.ksu.codes` on the existing public ports 80/443. Do not forward
8019 or expose the database, checkout, release tree or Caddy admin socket.

`deploy/prepare_hosting.py` prepares a hostname-scoped controller adapter and
checks that the existing sites' generated units and routes are unchanged.
`deploy/activate_linux.py` is the guarded initial activation: it requires the
Linux PASS receipt, exact input hashes, controller lock, database backup,
private candidate test, DNS/firewall/health gates, Caddy validation, verified TLS
and all-site smoke checks. Failed activation restores previous routing and
controller inputs while preserving the database.

After initial activation, update through the existing managed controller:

```bash
cd /home/dflanag3/webhost-sites/sites/cardboard.ksu.codes
git status --short
git pull --ff-only origin main
cd /home/dflanag3/webhost-sites
sudo python3 ops/webctl.py deploy cardboard.ksu.codes
python3 ops/production-smoke.py --address 127.0.0.1 \
  --scope server-loopback --output reports/private/cardboard-update.json
```

Reconcile dirty trees or divergent commits before pulling. The controller builds
a fresh locked runtime, tests it with a temporary isolated database, retains the
previous release and restarts only this site's service. Normal app deployment
does not reload Caddy. Roll back code with the controller's `rollback` command;
the persistent database remains in place. Do not rerun initial activation.
