# Linux autosave review

Source: 3e0becb. `tools/verify.py` exited 0: 44 independent acceptance and
39 production tests, zero failures/errors/skips; extended and autosave checks
passed. No Windows server or accelerated browser clock was used.

Inspected the five actual Chromium autosave captures. The upper-right status
clearly shows Unsaved changes / Autosave in 30s, Waiting for editing to pause,
Saving, Saved / Next save check in 30s, then Saved with the timer hidden. The
grid and simultaneous three views remain visible without header overlap.

Real PUT timestamps were 35.096s and 66.029s after the first edit. The first save
waited for a held stroke and a two-second pause; an edit during that response
survived and waited a full interval. The clean countdown made no request. A new
edit restarted the countdown, then explicit Ctrl+S flushed it at 99.468s.

Inspected isometric, top and side screenshots from the asymmetrical fixture:
continuous outlines, separated islands and the high floating cell are visible;
the side view retains thin material proportions. Inspected the full Letter
8x10-cut-sheet render and repeated-ring cut template: labels and print notices
fit outside cut paths, the 8x10 outline occupies one page, and the ring hole and
corner island remain separate paths. Independent PDF checks verify actual vector
scale; physical printing is not claimed.

Evidence includes build/test/server logs, source inventory, at least eight UI
PNGs, all five autosave states, multi-angle views, PDF renders, plans.pdf and
approved-bundle.zip. Live deployment checks are recorded separately under
`.lab/reports/autosave-public/`. Existing browser tabs need refreshing to load
the updated editor; intentional approval/download/navigation saves remain immediate.
