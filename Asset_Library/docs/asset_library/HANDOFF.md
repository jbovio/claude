# SRS Asset Library — session handoff / project status

> Context document so a fresh Claude Code session (or teammate) can pick this
> project up. Last updated: 2026-07-14. Companion docs: [`DESIGN.md`](DESIGN.md)
> (v1 design + production-hardening roadmap) and the package
> [`README.md`](../README.md) (usage/layout).

## What this is

**SRS Asset Library**: a browsable asset library for the studio. One web UI
(dark, minimal, Quixel-Bridge-style) that runs embedded in Maya, in the browser
for Blender/Unreal, or standalone (Qt), and lets artists browse published
assets/assemblies and **reference/import** them into the active DCC. Catalog
data comes from the Steamroller asset database (Postgres + Quart API in Docker).

## Architecture (all built and verified)

```
web UI (asset-library.html, served by each DCC's local bridge)
  ├─ fetchAssets() ──► Quart API  GET /asset-database/library/assets   (catalog read-model)
  ├─ discoverDCCs() ─► scans ports 8137–8147, /ping handshake → DCC pill (multi-DCC)
  └─ Reference/Import ─► POST /reference|/import to the chosen DCC's bridge
        └─ bridge_core → srs_resolve.acquire() → per-DCC importer (or built-in op_*)
```

## Where everything lives

| Piece | Path |
|---|---|
| **Rez package** (client/DCC side) | `C:\steamroller_pipeline\packages\steamroller\asset_library\9.9.99_dev\` — `package.py` requires `steamroller.core, client_database, Qt.py, maya…`, prepends `{root}/python`, sets `API_BASE_URL` |
| Tool code (namespace `steamroller.tools.asset_library`) | `…\9.9.99_dev\python\steamroller\tools\asset_library\` |
| Web UI (single file, vanilla JS, no build step) | `…\asset_library\web\asset-library.html` (+ `web/vendor/model-viewer.min.js`, vendored) |
| Shared bridge (HTTP server, port discovery, /ping, origin guard, STAGE_ENV injection) | `bridge_core.py` |
| DCC adapters (thin: USD ops + main-thread marshaling + UI) | `stage_maya.py`, `stage_blender.py`, `stage_unreal.py`, `stage_standalone.py` |
| Universal launcher (detects host DCC) | `launch_in_dcc.py` |
| Resolution layer (acquire + per-DCC import seams) | `srs_resolve/` |
| Thumbnail generator (Blender headless) | `media_gen.py` + `blender_usd_media.py` |
| API smoke test (run after every rebuild) | `…\9.9.99_dev\tests\smoke_api.py` |
| **API repo** (server side, Docker: hypercorn:8000 behind nginx:80) | `C:\steamroller_pipeline\packages\steamroller\api_database\database_GunicornDocker\` |
| Catalog read-model | `core_database\repositories\library\library_catalog_repo.py` (`LibraryCatalogRepository` — NOT the CRUD `library_repo.py`) |
| Catalog + media routes | `api_database\app\routes\library_catalog.py`, `routes\media.py` (registered in `app\__init__.py`, which also has the CORS hook) |
| Dev GLB for rockA (bind-mounted into container) | `api_database\dev_media\rockA_default_v004.glb` → resource id 14311 |

## Key decisions & conventions (locked)

- **1 card = 1 asset via its default variant** (name `'default'`, else lowest id).
  The other variants come in the entry's `variants` and are picked in
  Details > Variant (2026-11, see README "Variants"), not separate cards.
  Assemblies share the same grid with `kind: 'asset'|'assembly'` + a Kind filter
  chip; assembly ids are namespaced `asm-<id>`.
- **Path resolution**: full path = `library.root_path` + `resource.path`
  (resource paths are relative to their **published_library** root). All three
  layers compose with **dedup** (path already carrying the root, or OS-absolute,
  is used as-is — current mock data already includes the root `/assets`).
- **3D preview**: browsers can't read USD → the **publish exports a GLB and
  registers it as a regular resource** on the variant_version (detected by
  `type='glb'` OR `.glb` extension). The modal shows it via vendored
  `<model-viewer>`. Thumbnails: `media_gen.py` renders a PNG (Blender headless)
  and registers `type='thumbnail'`; API serves bytes at
  `GET /asset-database/media/<resource_id>` (allowlisted roots + preview types).
- **Drawer/modal content is composition-accurate**: picking a version rebuilds
  the tree from that variant_version's composition (model reps + LODs, looks →
  look_variants); assemblies show their **item recipe** (instances with
  variant/model/look/rig pins, transforms in tooltip; click jumps to the asset).
- **Reference / Import are real** in Maya (srs_resolve/import_maya: stamped
  reference in the active mayaUsd stage, the assembly's lookset selected),
  Blender (srs_resolve/import_blender) and standalone (download); Unreal stays
  a dry run until tested (`ASSET_LIBRARY_TEST_MODE=0`). `ASSET_LIBRARY_TEST_MODE=1`
  turns every adapter back into the dry run (only prints inside the DCC). See
  the README, "Reference / Import in each DCC". "get path" on the variant row
  only prints/toasts the assembled USD path (download not implemented yet).
- **Everything user-visible is branded SRS** (wordmark `SRS.`, Blender sidebar
  tab `SRS Library`); internal identifiers keep `stage`/`[Stage]`.
- **All code/comments/UI in English.**
- **XSS rule**: any DB/API string entering `innerHTML` goes through `esc()`.

## Integration seams (for other devs' libraries)

- `srs_resolve/acquire_nextcloud.py` — **download-based acquisition**
  (PIPELINE-2324), select with `SRS_ACQUIRE=nextcloud`. Built on the
  `lib_asset_fetch` package: every file of the version comes from the Nextcloud
  synced folder (placeholders hydrated) or is assembled in a local cache,
  downloading what is missing with `client_nextcloud` in a worker process.
  A BACKGROUND acquirer: `/reference` and `/import` answer 202 + an acquire job,
  the UI polls `GET /acquire/status?id=` and posts again once the job is done.
  See `lib_asset_fetch/9.9.99_dev/README.md`.
- `srs_resolve/import_{maya,blender,unreal}.py` — **per-DCC import-resolution
  libs** (not started). Contract: `resolve_import(usd_path, asset_id, version,
  mode)` on the main thread; activate with `register_importer(host, fn)`.
  Until registered, bridges fall back to the adapters' built-in `op_*`.
- `SRS_PATH_MAP=/assets=>S:/storage/assets` env for OS/mount prefix mapping
  (works today, no libs needed).
- `getCurrentUser()` seam (design only) for the future auth service.

## How to run

- **Any DCC** (Maya Script Editor / Blender Text Editor / UE Output Log→Python):
  `exec(open(r"C:\steamroller_pipeline\packages\steamroller\asset_library\9.9.99_dev\python\steamroller\tools\asset_library\launch_in_dcc.py").read())`
  (auto-detects host, points at `API_BASE_URL` env or `http://localhost`, safe to re-run).
- **Rez**: `rez env asset_library` (dev version resolves; `API_BASE_URL` set by package.py). Standalone: `rez env asset_library -- asset_library`.
- **API**: user runs Docker himself (`docker compose up --build -d` in
  `api_database\`). `.env` has DB creds (DB at 10.100.0.43).
- **After every rebuild**: `py -3 tests\smoke_api.py` (validates catalog/media/drill-down contract; all green as of last run).

## Gotchas (hard-won)

- **bind-mount vs image**: `api_database/` (routes) is bind-mounted → `docker
  compose restart assetdatabase` suffices; `core_database/` (repos/read-model)
  is baked into the image → needs `--build`.
- API **500s transiently** while the DB pool warms up after a rebuild — the UI
  retries 3×; curl may need a retry too.
- The Python `steamroller` namespace is stitched by `steamroller.core.package.setup`;
  asset_library's `__init__.py`s call `pkgutil.extend_path` first and package.py
  **prepends** PYTHONPATH — don't revert that (fixes `No module named steamroller.core`).
- Maya panel close **stops its bridge** (ghost-bridge fix); bridges pick the
  first free port in 8137–8147; the UI connects to the bridge that served it
  (`STAGE_ENV.bridgeOrigin`).
- Bridge main-thread timeout returns **202/pending** ("still processing — don't
  retry") because the queued op still runs.
- DB quirks: `status` mostly null (only assemblies publish `'published'`;
  supervisors set it from the Curate panel, values in `type.version_status`,
  migration 007); `size` untracked; tags exist since migration 007
  (`asset_tag` / `assembly_tag`), `department/deps` still have no schema
  backing (placeholders); resource.type is free text (a `'gld'`
  typo happened — read-model tolerates via extension match).

## Current state / what's next

Working & verified against real data (101 mock assets + rockA + forestSet
assembly): grid, multi-token filters (Kind/Library/Project/Type/Status) +
active-filter chips, search, modal with composition tree + assembly items +
version compare, 3D GLB viewer (rockA), multi-DCC bridges, dry-run messages in
all three DCCs, smoke test green.

Done since (PIPELINE-2277): SRA token auth + per-project roles (artist /
supervisor / admin), Curate panel (description, type, tags, version status,
project links), multi-select batch link / unlink, admin "View as" — see the
package README "Roles: artist and supervisor".

Pending (user-side): run `media_gen` to backfill thumbnails; thumbnail editing
from Curate; department/deps schema + type constraints; remaining Phase-1 UI (search operators, group-by, saved
views, favorites — needs backend + user seam); async job model when NextCloud
lands; server-side pagination beyond ~1k assets; real download for "get path".
Open question for the publish owner: will resource paths be stored relative
(`rockA/default/...`) going forward? (dedup handles both, but document it).
