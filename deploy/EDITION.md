# Cardboard desktop

The managed site at [cardboard.ksu.codes](https://cardboard.ksu.codes/) serves a stateless window onto the Cardboard edition of [WebOS](https://ksu.codes/). The address stays visible. Sign-in, user registration, Files and project requests run inside the WebOS origin. Browser privacy settings may require signing in again with the same WebOS credentials.

The [desktop](https://github.com/CC-David-CC/desktop/tree/webos/cardboard-20261228) starts the workshop in a separate layout with a four-item menu. Opening the workshop from CAD on the regular desktop uses the same project library. The smaller menu changes navigation only. The gateway authenticates each operation.

## Graphics support

**CPU preview** means the browser could not start or keep a WebGL 2 context.
Continue using the grid, the three model views and Explore 3D normally. Both
renderers use the same mesh, selection and camera. Fine edges and lighting
can look different. Complex scenes can respond more slowly on the CPU.
The preview returns to WebGL if the browser restores the lost context.

**Preview off** means neither drawing method worked. Continue on the grid
and use **Fabricate** to download the plans or the laser files. A graphics
failure does not change the project, its approval or the generated files.

The separate VectorCraft browser editor needs WebGL 2. When it is unavailable
on the Cardboard desktop, use **Back to Cardboard** or **Open Files**. You can
download the Illustrator file and open it on another computer.

## Source and deployment

1. Use the [parent guide](https://github.com/CC-David-CC/WebOS/blob/webos/cardboard-20261228/deploy/CARDBOARD.md) and its exact Git pins to assemble the desktop, app bundle, signed gateway and PostgreSQL migrations. The print adapter builds against the VectorCraft library pinned in `laser/vectorcraft.rev`. This does not replace the installed VectorCraft editor.
2. Run the workshop tests with `node --test tests/*.test.mjs` and the host checks with `python -m pytest tests/test_shell.py`. The independent classic Linux suite remains available with `python tools/verify.py`.
3. The managed host profile in `deploy/cardboard_hosting.py` installs only `shell/` and its locked runtime. The entry point is `shell.main:app`. Set `CARDBOARD_MAINTENANCE=1` while the matching WebOS release is unavailable. Restart the shell after unsetting it.
4. Check the browser at both addresses. Verify the four menu entries, save a design, preview and download it, and open the same revision through CAD. Confirm an unrelated account cannot read it.

## Storage

The shared account service owns credentials. WebOS Files stores revisions with normalized design and approval records in PostgreSQL. **My projects** is the project catalog. Downloaded PDF, Illustrator and ZIP files are separate exports. A project does not create a duplicate document in the Files browser.

The shell has no account or project store, proxies no passwords and accepts no legacy account API writes. The old standalone migration scripts and storage map describe a retired service. Never run them against the active site. Keep any offline archive outside Git and the web roots.
