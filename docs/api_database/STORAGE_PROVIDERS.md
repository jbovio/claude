# Storage providers: on-demand asset files (PIPELINE-2324)

> Status: implemented (lib_asset_fetch 0.1.0, api_database `/files` routes,
> Asset Library `SRS_ACQUIRE=nextcloud`). On under rez: asset_library's
> package.py (9.9.99_dev) sets `SRS_ACQUIRE=nextcloud`; `storage` is the
> default only outside rez. Not in a released package yet.

## Open questions

- Do all workstations use Nextcloud virtual files (`wincfapi`), or do some use
  selective sync? Both work. This only changes how often the cache is used.
- For the `client_nextcloud` owner:
  - Is the proxy root (`Pipeline/...`) the same for every user?
  - What is the Nextcloud folder of each library root (`/steamroller` → ?)?
  - Can downloads be written to disk while streaming instead of kept in memory?
  - Which Python should `package.py` require (it says 3.7; `lib_sra_auth` needs 3.13)?
- Do published USDs always use relative paths for payloads and textures?
- Should the cache get a size limit or a "clear cache" action?

## Decision

Nextcloud is the source of truth. Workstations hold part of it, and anything
missing is fetched on demand. The asset DB stores only relative paths
(starting with the library root) and never learns about storage services or
sites, as in [MULTI_SITE_STORAGE.md](MULTI_SITE_STORAGE.md). Storage is
swappable: the DCC side talks to a provider interface, and `client_nextcloud`
is one provider.

## Pieces

| Piece | Where | Role |
|---|---|---|
| File manifest | `GET /asset-database/variant-versions/<id>/files`, `GET /asset-database/assembly-variant-versions/<id>/files` (`routes/version_files.py`, `repositories/resource/version_files_repo.py`) | Every file a version needs, transitively. Assemblies include members down nested assemblies; members the caller may not read are left out and counted in `hidden_members`. Read-only. |
| Client | `ResourceClient.get_version_files(id, kind)` | Python 3.7 client call. |
| `lib_asset_fetch` package | `lib_asset_fetch/9.9.99_dev` | Resolver (remote / synced / cache path), file state (placeholder detection), acquisition, providers, worker process, background jobs. |
| Asset Library | `srs_resolve/acquire_nextcloud.py`, `bridge_core.py`, `asset-library.html` | Background acquirer. `/reference` and `/import` answer 202 + job, `GET /acquire/status`, progress in the status bar. |

## Flow

1. The Asset Library posts Reference / Import with the version id and kind.
2. The bridge starts an acquire job and answers 202.
3. The job asks the API for the manifest and resolves each path:
   - remote: `ASSET_FETCH_REMOTE_ROOTS`, e.g. `pipeline=>Pipeline`;
   - synced folder: read from `nextcloud.cfg`;
   - cache: `%LOCALAPPDATA%\steamroller\asset_cache`.
4. If all files are in the synced folder, the job hydrates the placeholders and
   the version opens there. Otherwise the whole version is assembled in the
   cache: cached files are kept, synced files are copied, and missing files are
   downloaded by the provider.
5. The UI polls the job, then posts again, and the bridge opens the local path.

The `nextcloud` provider runs `client_nextcloud` in
`rez env lib_asset_fetch lib_sra_auth python-3.13`, so aiohttp, qasync and PyQt
never load in a DCC. This is the same pattern as client_database's SRA login.

## Rules

- Never write into the Nextcloud synced folder: the desktop client owns it.
- Every download goes to `<file>.part` and is renamed when complete. A file
  that exists is valid, because published files are immutable.
- One place per version (synced folder or cache), never mixed, so relative
  references between its files resolve.
- `client_nextcloud` is used as it is; changes go through its owner.

## Rollout

1. Deploy api_database: `docker compose up --build` (`core_database` changed).
   There is no migration.
2. Release `lib_asset_fetch` and the new `client_database` / `asset_library`.
3. `SRS_ACQUIRE=nextcloud` is already set by asset_library's `package.py`
   (rez `.set` replaces a per-user value, so change it there, or test outside
   rez). Check one asset and one assembly on a workstation with and without the
   desktop client (`ASSET_FETCH_SYNC_ROOT=none` simulates "without").
