# GitHub publication preparation

Prepared 2026-11-08. Target: https://github.com/CC-David-CC/cardboard.ksu.codes

## Source and history review

The existing main branch contains eight commits. A pattern scan examined 503
reachable file objects for private key material, common GitHub/AWS credentials,
and obvious quoted password/token assignments. It found no matches. Bundled ZIPs
were checked for database, environment, and private-key filenames; none were found.
This is a bounded review, not a guarantee that every possible secret is absent.

Tracked evidence contains internal hostnames, paths, and synthetic test-account
identifiers. Historical public probes report their disposable accounts removed.
The source history attributes commits to David at code.contractors. No live
SQLite account/project database is included in the tracked tree. Runtime data
and virtual environments remain ignored. The Three.js MIT notice is retained.

## README and screenshots

README.md now introduces the project, links to the running site, explains local
setup and editing/printing, and uses actual application screenshots. Historical
hosting notes are preserved in docs/OPERATIONS.md. Screenshot provenance and
visual findings are in docs/screenshots/README.md. Captures used only built-in
examples and an isolated disposable local database, not production accounts.

## Fresh validation

Receipt: .lab/reports/20261108T223048Z/receipt.json
Status: PASS. 44 independent acceptance + 39 production tests; no failures,
errors, or skips. Build, dependency check, fixture selfcheck, browser/PDF checks,
extended checks, ten-user concurrency, and real-time autosave checks passed.
The application was exercised on this Ubuntu 26.04/Python 3.14 workstation with
Playwright's explicitly selected Ubuntu 24.04 Chromium fallback. The supported
production target remains the existing Linux/Python 3.12 environment. This does
not establish official Playwright support for Ubuntu 26.04.

## Remaining publication item

David's License is being designed as a reusable custom license. Its discussion
draft is not an adopted license. Resolve the operative wording before pushing
this preparation branch to the public GitHub repository. No runtime feature,
DAO, remote connection, production deployment, or new permission mechanism is
implemented by these documentation changes.
