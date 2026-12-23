# Steamroller asset-database packages

Rez packages of the asset-database stack. Each one is its OWN git repo:

| Package | Path | What it is |
|---|---|---|
| `api_database` | `api_database/` | REST server (Quart + Hypercorn + psycopg3, behind nginx), Docker Compose |
| `client_database` | `client_database/9.9.99_dev/` | Python client (`steamroller.tools.client`) the pipeline uses instead of raw HTTP |
| `database_examples` | `database_examples/9.9.99_dev/` | Runnable example scripts that exercise the client end to end |
| `asset_library` | `asset_library/9.9.99_dev/` | Asset browser UI (PyQt6); also sets `API_BASE_URL` (see below) |
| `lib_asset_fetch` | `lib_asset_fetch/9.9.99_dev/` | Gets a version's files local (Nextcloud synced folder or download cache); storage providers (PIPELINE-2324, see its README) |
| `client_nextcloud` | `client_nextcloud/9.9.99_dev/` | Nextcloud Proxy API client. **Owned by another programmer: never change it without the owner's review**; lib_asset_fetch uses it as is |

Longer docs already exist, read them before changing the related area:
`api_database/README.md`, `api_database/docs/` (`Architecture_api_database_and_client_database.md`,
`MATERIALS_AND_TEXTURES.md`, `COMPATIBILITY*.md`, `SHOT_DESIGN.md`, `SEQUENCE_DESIGN.md`,
`ASSEMBLIES.md`: an assembly from the layout USD to the Asset Library and a DCC),
`api_database/database_GunicornDocker/core_database/migrations/README.md`,
`api_database/docs/ROUTES.md` (every route, generated) and
`client_database/9.9.99_dev/docs/CLIENT_API.md` (the Python client reference).
Operations guides (environments, Komodo deploy, volumes, permissions, migrations
procedure, backups, runbook) live in `api_database/docs/ops/` (index `README.md`
with a status per guide). Documentation is written in English; guides with open
questions list them at the top instead of guessing.

## Environments and `API_BASE_URL`

Every client call reads `API_BASE_URL` (`XxxClient.from_env()` raises if unset, and so
do `LookShading` / `AssetTextureSets.fetch`; the four `*Summary` views fall back to
`http://localhost`).

| URL | What |
|---|---|
| `http://10.100.0.43:82` | DEV sandbox (containers run in Komodo on that host; Postgres at `10.100.0.43:5432`) |
| `http://10.100.0.43:81` | PRODUCTION asset database |
| `http://localhost:81` | local Docker Compose (`NGINX_PORT` defaults to 81) |

- Inside `rez env database_examples` the value comes from `package.py` of BOTH
  `client_database` and `asset_library`; `asset_library` is applied later and WINS.
  Change the two together or the sandbox/production switch silently does nothing.
- The user's Windows user-level env var `API_BASE_URL` is `http://localhost:81`; it
  applies when scripts run outside rez.
- The rez python is **3.7** (`python-3.7`): keep client and example code 3.7-compatible
  (`from __future__ import annotations` for `list[int]`-style hints, no walrus, no
  `match`). The API itself runs on python 3.12 inside Docker.

## api_database

- Routes live in `database_GunicornDocker/api_database/app/routes/` (one blueprint per
  entity, `publish.py` for the multi-step publishes); ALL SQL is in
  `database_GunicornDocker/core_database/` (`repositories/`, `publish_services/`).
  After adding or changing a route, regenerate `docs/ROUTES.md` with
  `python docs/tools/gen_routes_md.py` (`--check` fails when it is stale); a route's
  description there is its handler's docstring, so write one.
- Compose hot-mounts the app layer; `core_database/` is COPY-ed into the image, so a
  change there needs `docker compose up --build`.
- Schema is migration-driven and append-only: `core_database/migrations/NNN_*.sql`.
  The 001-027 chain was consolidated on 2026-11-04 into `001_baseline.sql` (old files in
  `_archive_pre_consolidation_2026-11-04/`); after it come the PIPELINE-2277 permission
  migrations `002_project_user_source.sql`, `003_user_global_role.sql`,
  `004_library_project.sql`, `005_library_user.sql` and `006_library_visibility.sql`
  (each with a `_support_00N/` folder of hand-run SQL), then `007_tags_and_version_status.sql`
  (tags + version status vocabulary) and `008_drop_belongs_project_id.sql` (an asset's /
  assembly's projects are ONLY its `*_project` links now) and `009_entity_is_public.sql`
  (`is_public` record kept by triggers) and `010_publish_event_log.sql` (publish log,
  `audit.publish_event`, append-only), `011_tag_title_case.sql` (tags in title case) and
  `012_user_favorites.sql` (per-user favorites, `docs/FAVORITES.md`); the next one is
  `013_*.sql`, idempotent.
  `_`-prefixed folders are support/rollback scripts and archives the runner ignores.
- Sharing an asset / assembly with a project = adding an `asset_project` /
  `assembly_project` link (its members then see it). The Asset Library's Details
  edits them as "Projects"; "Published for" there is the read-only
  `published_project` of the versions. A link needs the project -> library pair.
  The scoped catalog (`AUTHZ_MODE=enforce`, non-admin) masks a version's
  `published_project` / `_id` of a project the caller is not in
  (`published_project_hidden: true`, shown as `****`; `_mask_published_projects`
  in `library_catalog_repo.py`, so it needs `docker compose up --build`).
- `GET /me` also returns `library_access` (every library: `read` all / projects /
  hidden + `publish_projects`), for the Asset Library's user panel (click the name).
- Public / Private: the shared project (`AUTHZ_SHARED_PROJECT`, renamed from `SHARE`
  to `public` by `_support_009/rename_share_to_public.sql`) is shown in Details as the
  "Visibility" switch, never as a project. `/me` returns `shared_project`. Linking /
  unlinking it needs only `supervisor` in the entity (no role there, no library pair:
  `authz.require_link`). `asset.asset.is_public` / `assembly.assembly.is_public` (009)
  are a record only, kept by triggers, never read for access.
- **Migrations are applied by the user by hand.** Write the SQL and hand it over; never
  run it against the real database.
- `.env` holds real DB credentials: do not read it into the conversation or copy it.
- Unit tests: `python test/test_publish_payloads.py` from the `api_database/` root
  (unittest, run by path; pytest is not installed). `core_database/connection.py`
  `load_dotenv()`s the local `.env` on import, so a test that calls `authz.register()`
  must pin or pop the `AUTHZ_*` variables it depends on.
- Local end-to-end without the real DB: a throwaway PostgreSQL 18 cluster
  (`C:\Program Files\PostgreSQL\18\bin`, spare port, NOT 5432), apply migrations in
  order + `core_database/seed_reference_data.sql`, start the app with Python 3.12
  (`C:\Libraries\python\Python312\python.exe`) using a `SelectorEventLoop` and `DB_*`
  set in `os.environ` before importing the app; then run the examples with
  `API_BASE_URL=http://127.0.0.1:<port>`. On Windows kill EVERY pid listening on the
  port before restarting the API, the oldest one keeps answering.

## client_database

SRA auth (`auth.py`, opt-in with `API_AUTH_ENABLED=1`): `ApiClient._send` adds
`Authorization: Bearer <token>` from the token file lib_sra_auth shares
(`<REZ_INSTALL_PATH>/auth/token.txt`), caches the refreshed token the API returns and,
on a 401, logs in ONCE and resends. lib_sra_auth needs Python 3.13 + Qt, so it is never
imported here: the login runs `bin/sra_login.py` in `rez env lib_sra_auth python-3.13`.
`API_AUTH_INTERACTIVE=0` (farm) raises `AuthError` instead of opening the login;
`python -m steamroller.tools.client.login` caches a token ahead of time. api_database
validates them since PIPELINE-2271 (`app/auth.py`, `AUTH_MODE` off / log / enforce, see
its README "Authentication"); auth stays off by default on both sides.

`python/steamroller/tools/client/` — the pieces the examples use most:

- `PublishClient.publish_shading(representations, variant_resources=..., look_resources=...,
  look_variant_resources=..., project_id, user_id, asset_name, library_id, variant_name,
  look_variant_name)` — ONE call / one transaction for textures + texture sets + binding.
  Also `publish_model(s)`, `publish_look(s)`, `publish_light`, `publish_motion`,
  `publish_assembly`, `publish_shot*`, `publish_sequence*`, each with a `validate_*`
  (dry run) and most with `*_verify` / `*_report` helpers.
- `AssetSummary(asset_name, library_id)` — `next_variant_version(variant)`,
  `next_look_versions(variant, look_variant_name=)`, `next_shading_versions(variant,
  look_variant_name=, representation_name=, representation_type=, textures=[], texture_sets=[])`
  -> `{"textures": {name: v}, "texture_sets": {name: v}, "binding": v}`.
- `LookShading.fetch(asset, library, variant, look_variant)` -> `.representation("hero")`
  with `.binding`, `.texture_sets` (TextureSetView: `.version`, `.materials`, `.maps`, `.textures`),
  `.texture_set(name)`, `.tiles`, `.maps`, `.tiles_of(set)`, `.maps_of(set)`, `.tiles_of_map(name)`,
  `.next_version(map)`, `.next_texture_set_version(set)`.
- `TextureClient.check_path(path, library, asset=, variant=, look_variant=,
  representation_type=, texture_set=)` / `check_paths([...])` -> `status` in
  `published | new_version | new_texture | asset_not_found | unknown`, plus `identity`
  (`name`, `udim` read from the FILE NAME `<map>.<udim>.<ext>`), `latest_version`,
  `next_version`, `lookup`.
- `LibraryClient.from_env().get_by_name(name)` -> `.id`, `.root_path`.
- `AssetClient.get_or_create_asset(name, library, project_id=...)` -> `(Asset, created)` and
  `AssemblyClient.get_or_create(...)` -> `(dict, created)`: the id / uuid BEFORE a publish (a new
  one is empty: no variant, no version); then publish with `asset_id` / `assembly_id`.

### `assetdb_manager` — the admin CLI

`bin/assetdb_manager.bat` / `bin/assetdb_manager` (on `PATH` in `rez env client_database`)
run `python -m steamroller.tools.client.admin_cli`. `admin_cli.py` builds the parser
(`build_parser()`, `main(argv, clients=None)`) and keeps the ShotGrid sync commands;
the people / project / library commands live in `permissions_cli.py` (`register(sub)`,
`run(args, clients)`, one `cmd_*` handler per command in `HANDLERS`; `Clients` bundles
`UserClient` / `ProjectClient` / `LibraryClient` and is replaced by fakes in the tests).
Full reference: `client_database/9.9.99_dev/README.md`; the rules behind it:
`api_database/docs/ops/PERMISSIONS.md`.

```
assetdb_manager whoami
assetdb_manager user show --email X | --id N | --sg-id N        [--json]
assetdb_manager user list [--search txt] [--no-sg]
assetdb_manager project members --project NAME | --project-sg-id N
assetdb_manager project add|remove --email X --project NAME [--role viewer|publisher|supervisor|admin] [--apply]
assetdb_manager library list
assetdb_manager library show --library NAME
assetdb_manager library add|remove|hide --library NAME --email X [--email Y] [--emails-file f.txt] [--apply]
assetdb_manager library private|public --library NAME [--apply]
assetdb_manager library link|unlink --library NAME --project NAME [--apply]
assetdb_manager sync-shotgrid [--steps projects,users,memberships] [--force] [-v] [--apply]
assetdb_manager sync-projects [--active-only | --statuses 'Active*,Completed'] [-v] [--apply]
```

- Every command that writes is a DRY RUN unless `--apply`: it prints the current state,
  `Will: ...`, then `DRY RUN: nothing was written`. Keep that convention for new commands.
- Everything except `whoami` / `user list` needs the global role `admin` on a verified
  token (403 -> hint). A 404 from an admin route = the API lacks the PIPELINE-2277 code.
- What each command writes: `project add/remove` -> `project.project_user` manual rows
  (ShotGrid rows are the sync's: `remove` says so instead of deleting them);
  `library add` -> `library.library_user` role `viewer` (member / reads all),
  `hide` -> role `none`, `remove` -> deletes the row; `private/public` ->
  `library.library.visibility`; `link/unlink` -> `library.library_project`.
- API routes behind it (admins only, `routes/user_access.py` + `routes/library_access.py`):
  `GET /users/<id>/access`, `POST/DELETE /users/<id>/projects[/<pid>]`,
  `POST/DELETE /users/<id>/libraries[/<lid>]`, `GET /projects/<id>/members`,
  `GET /libraries/<id>/access`, `PUT /libraries/<id>/visibility`,
  `POST/DELETE /libraries/<id>/projects[/<pid>]`.
- Tests: `python tests/test_permissions_cli.py -v` from `client_database/9.9.99_dev/`
  (no API); run it with the rez python 3.7 too
  (`D:\steamroller_pipeline\packages\python\python\3.7\bin\python.exe`).
- The `user_manager/` scripts in database_examples do the same through the client and
  stay as examples; day-to-day administration goes through `assetdb_manager`.

Domain rules the client and the API enforce (see `docs/MATERIALS_AND_TEXTURES.md`):

- Every resource path is relative and MUST start with `library.root_path`
  (seed library `pipeline`; the local test seed uses `steamroller` with `/assets`).
  The leading slash is optional: `assets/x.usd` == `/assets/x.usd` under `/assets`.
- A texture is a MAP: all its UDIM tiles share one version; a new or changed tile
  versions the whole map, so every tile is sent again.
- A TEXTURE SET is the version stream of the shading: each texture_set_version holds its
  material file(s) and pins the maps they use. A map is not owned by a set, several
  texture sets may use it. There is no material entity since migration 021.
- The binding is regenerated in EVERY shading publish; every `publish_shading` bumps
  variant + look + look_variant versions.
- Names (maps, texture sets): `a-z 0-9 _` only.

## database_examples

`python/steamroller/tools/examples/`. The package `README.md` maps every folder
(each one has its own README with order, env defaults and a "Status") and lists the
known broken scripts:

- `replicate_cube_publishes/` is the canonical lifecycle: `001..019_*.py` run in order
  by `run_all.py` (it only picks `NNN_*.py` in ITS folder; `--dry-run` forces every step
  to validate via `RUN_ALL_DRY_RUN=1`). `querys/` holds standalone read/check examples
  that are NOT part of the sequence. `primitive/`, `lv_assets/`, `lv_assemblies/`,
  `singleAssembly/`, `singleShot/`, `singleSequence/`,
  `UnrealEngine_examples/posterPillar/` follow the same pattern for other entities.
- Stale, do not use as a reference: `replicate_rock_publishes/` (calls the removed
  `publish_textures`), `test/`, `replicate_cube_publishes/_replaced/`.
  When a README's "Status" names a broken script, fix the script or update the README.
- `../user_manager/` (next to `examples/`): user / permission examples (`whoami.py`,
  `user_access.py`, `user_project.py`, `user_library.py`, `library_access.py`,
  `sync_users_from_shotgrid.py`, CRUD scripts), dry run unless `--apply`; the same
  operations are in `assetdb_manager` (see client_database above).
- `_bootstrap.py` (imported by every script) fixes `sys.path` so the scripts run
  WITHOUT rez; from `querys/` the import goes two levels up (`..`, `..`).
- Context env vars: `PROJECT_ID`, `USER_ID`, `ASSET_NAME` (`cube`), `LIBRARY`
  (`pipeline`), plus `API_BASE_URL`.
- Run: `rez env database_examples` then `python <script>.py` at the rez prompt
  (`> $`), not inside the Python REPL. Check the URL with `echo $env:API_BASE_URL`
  (the rez shell is PowerShell).

Conventions for a new example script: English module docstring that explains the
scenario first, a `Context` block of constants read from env, the `RUN_ALL_DRY_RUN`
early exit if it publishes, `# ===` section banners, one `publish_*` call, then a
printed summary of the result. Keep standalone examples short and linear; general
machinery (loops over representations, `SESSION` dicts) belongs in the numbered steps.

## lib_asset_fetch (PIPELINE-2324)

- Asset Library Reference / Import with `SRS_ACQUIRE=nextcloud` runs
  `srs_resolve/acquire_nextcloud.py` as a background job. The bridge answers
  202 + `acquire`, the UI polls `GET /acquire/status?id=`, then posts again.
- The file list comes from `GET /asset-database/variant-versions/<id>/files` and
  `.../assembly-variant-versions/<id>/files` (`routes/version_files.py`,
  `repositories/resource/version_files_repo.py`: read-only, no migration, but
  `core_database` needs `docker compose up --build`). Client:
  `ResourceClient.get_version_files(id, kind)`.
- The DCC side is stdlib only. `client_nextcloud` runs in a worker process
  (`rez env lib_asset_fetch lib_sra_auth python-3.13`), because its `package.py`
  pins python-3.7, so the backend puts it on `sys.path` itself.
- Never write into the Nextcloud synced folder (the desktop client owns it):
  downloads go to the cache. Tests: `python tests/test_lib_asset_fetch.py`
  (lib_asset_fetch), `python test/test_version_files.py` (api_database), and
  `python/steamroller/tools/asset_library/tests/test_acquire_http.py` (asset_library).

## Working with the user

The user writes in Spanish; reply in Spanish. Code, comments and docstrings stay in
English like the surrounding files. Do not run anything against the production or
sandbox database that writes data unless asked; prefer `--dry-run` / `validate_*`.
