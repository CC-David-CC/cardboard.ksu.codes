> **Historical standalone installation.** The hosted workshop now uses shared WebOS accounts and PostgreSQL. Follow [the current hosting guide](EDITION.md). Keep the classic database and transfer procedures offline.

# Production deployment record

Live URL: https://cardboard.ksu.codes
Host: box-webhost, Ubuntu / Python 3.12.
Active application release: 20261023T042003353012Z-541aac07.
Application source commit: 3e0becb (subsequent documentation/evidence commits do
not change the running application). Source of record remains box-git main.

Linux verifier: 20261023T041133Z, exit 0, PASS, 44 acceptance +39 production,
zero failures/errors/skips, all extended checks passed. Runtime application bytes
were checked against that run's source inventory. Runtime dependencies use the
minimal pinned Linux requirements.lock.txt. No Windows runtime was transferred.

The existing local database was privately backed up, integrity checked and
transferred. Persistent production data and preview caches are under
/var/lib/cardboard-studio, outside immutable releases and Git. The initial SQLite
SHM ownership error was detected by a public signup test, corrected, and covered
by a write-readiness regression. Maintenance now uses the service UID and all
transfer connections explicitly close. Failure evidence was retained.

Public Chromium verified trusted HTTPS, signup, Secure/HttpOnly sessions,
autosave and reload through the proxy, approval, PDF/ZIP downloads, cross-origin
write rejection, logout revocation and public attribution. Disposable accounts
were removed by exact identity. Isolated Linux browser proof also verified
paginated catalog, confirmed removal and actual two-finger Fly/Orbit gestures.

A real service restart preserved the account/project/approval state digest and
SQLite integrity; the deployed application matches the Linux-verified bytes.
All nine managed sites passed final production smoke checks. Existing routes,
firewall, router settings and native services were preserved. Backend8019 remains
loopback-only; only existing public80/443 are used. Caddy manages certificate
renewal. The temporary Windows localhost server is stopped.

Storage locations and future update/rollback commands: deploy/STORAGE.md.
Evidence: .lab/reports/20261023T041133Z, .lab/reports/autosave-public and the
historical initial launch under .lab/reports/linux-public-launch.
Physical touchscreen/printer testing and independent-WAN testing are not claimed.
Local deployment snapshots are not a scheduled/off-host backup service.
