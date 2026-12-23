# client_database — Python client reference

Developer reference of `steamroller.tools.client`, the Python client of the
asset-database API. Read it to write a publish or query script. Code:
`python/steamroller/tools/client/`.

Other docs, not repeated here:

| Topic | Doc |
|---|---|
| `assetdb_manager` CLI (people, projects, libraries, ShotGrid sync) | [`../README.md`](../README.md) |
| Environment setup, first run, local API | [`../SETUP_STEPS.md`](../SETUP_STEPS.md) |
| `AssetSummary` in depth | [`ASSET_SUMMARY.md`](ASSET_SUMMARY.md) |
| Texture maps, texture sets, bindings, UDIMs | [`MATERIALS_AND_TEXTURES.md`](../../../api_database/docs/MATERIALS_AND_TEXTURES.md) |
| Assemblies | [`ASSEMBLIES.md`](../../../api_database/docs/ASSEMBLIES.md) |
| Shots / sequences | [`SHOT_DESIGN.md`](../../../api_database/docs/SHOT_DESIGN.md), [`SEQUENCE_DESIGN.md`](../../../api_database/docs/SEQUENCE_DESIGN.md) |
| Compatibility (model / look / texture / light) | [`COMPATIBILITY_GUIDE.md`](../../../api_database/docs/COMPATIBILITY_GUIDE.md) |
| Publish log | [`PUBLISH_LOG_GUIDE.md`](../../../api_database/docs/ops/PUBLISH_LOG_GUIDE.md) |
| Roles and permissions | [`PERMISSIONS.md`](../../../api_database/docs/ops/PERMISSIONS.md) |

---

## 1. What it is

A set of thin HTTP clients, one per area of the API, plus read-only "views"
that fetch a whole tree in one or a few calls. Every client subclasses
`ApiClient` (`http.py`); it sends JSON over `requests` and turns HTTP errors
into exceptions (section 3).

```python
from steamroller.tools.client import PublishClient, AssetSummary, LookShading

pub = PublishClient.from_env()                    # base URL from API_BASE_URL
pub = PublishClient("http://127.0.0.1:8000")      # or an explicit base URL
```

- `XxxClient.from_env()` reads `API_BASE_URL` and raises `ValueError` when it is
  not set. `XxxClient(base_url)` takes the URL as given (a trailing `/` is
  stripped).
- The views do not all behave the same when no URL is given:
  - `LookShading.fetch(...)` and `AssetTextureSets.fetch(...)` take
    `base_url=None` and then call `TextureSetClient.from_env()` (so `ValueError`
    without `API_BASE_URL`).
  - `AssetSummary`, `AssemblySummary`, `ShotSummary`, `SequenceSummary` take
    `base_url=None` and fall back to `os.getenv("API_BASE_URL", "http://localhost")`:
    without the variable they silently target `http://localhost`.
- The rez package (`package.py`) puts `python/` on `PYTHONPATH`, `bin/` on
  `PATH`, sets `API_BASE_URL` (the DEV sandbox) and `API_AUTH_ENABLED=1`.
- Python 3.7 compatible: every module starts with
  `from __future__ import annotations`, so annotations such as `list[dict]` or
  `dict | list` are never evaluated. The package imports under the rez
  `python-3.7` (checked with `D:\steamroller_pipeline\packages\python\python\3.7\bin\python.exe`).
  The only third-party dependency is `requests`.

Return types: the CRUD clients mostly return dataclasses from
`steamroller.tools.client.models` (`Asset`, `VariantVersion`, `Resource`, ...,
each with `from_dict`). The publish calls, the shot / assembly clients and
most "composition" / "lookup" calls return the raw JSON (`dict` / `list`).

---

## 2. Configuration (environment variables)

Every variable the package reads (`os.getenv` in `http.py`, `auth.py` and the
summary modules):

| Variable | Default | Effect | Read in |
|---|---|---|---|
| `API_BASE_URL` | none (`from_env` raises `ValueError`); `http://localhost` in the four `*Summary` facades | Base URL of the API | `http.py`, `asset_summary.py`, `assembly_summary.py`, `shot_summary.py`, `sequence_summary.py` |
| `API_AUTH_ENABLED` | off | `1` / `true` / `yes` / `on` (case-insensitive) sends the SRA token on every request | `auth.py` |
| `API_AUTH_INTERACTIVE` | `1` (on) | Anything other than `1/true/yes/on` never opens the login: `AuthError` instead. Use `0` on the farm / headless | `auth.py` |
| `SRA_AUTH_URL` | `https://auth.pipeline.steamrolleranimation.com` (`auth.DEFAULT_AUTH_URL`) | Auth server for `verify` and the login | `auth.py` |
| `SRA_TOKEN_FILE` | `<REZ_INSTALL_PATH>/auth/token.txt` | Token cache, shared with `lib_sra_auth` | `auth.py` |
| `REZ_INSTALL_PATH` | `D:\steamroller_pipeline` | Only used to build the default `SRA_TOKEN_FILE` | `auth.py` |
| `API_CONNECT_TIMEOUT` | `10` s | Connect timeout of every request | `http.py` |
| `API_READ_TIMEOUT` | `60` s | Read timeout of GET requests | `http.py` |
| `API_WRITE_TIMEOUT` | `300` s | Read timeout of POST / PUT / PATCH / DELETE (the publishes) | `http.py` |
| `SRS_CLIENT_NAME` | name of the running script (`sys.argv[0]`), else `python` | `tool=` part of the `X-SRS-Client` header | `http.py` |
| `REZ_CLIENT_DATABASE_VERSION` | `unknown` | `client_database/<version>` part of the `X-SRS-Client` header | `http.py` |

Notes:
- Timeout values that are not a positive number fall back to the default.
- `X-SRS-Client: client_database/<version> tool=<tool> host=<hostname>` (cut to
  500 chars) is sent on every request. The API records it in the publish log
  (`client_info`). It is computed once, **at import** of `http.py`: set
  `SRS_CLIENT_NAME` before importing the package.
- `HealthClient.check()` does not use this machinery: it calls `requests.get`
  directly, with its own `timeout` argument, no auth header and no
  `X-SRS-Client` header.

---

## 3. Errors

| Exception | Import path | Base class | Raised when |
|---|---|---|---|
| `ApiError` | `steamroller.tools.client` (defined in `.http`) | `Exception` | Any non-2xx answer not covered below (400, 401 after the retry, 403, 5xx ...), or a 2xx body that is not JSON. `.status_code` holds the HTTP code |
| `NotFoundError` | `steamroller.tools.client` (`.http`) | `ApiError` | HTTP 404. Message = the body's `error`, else `Not found` |
| `ConflictError` | `steamroller.tools.client` (`.http`) | `ApiError` | HTTP 409 (name already used, SG id already linked, ...) |
| `ApiTimeoutError` | **only** `steamroller.tools.client.http` (not exported by the package) | `ApiError` | A connect or read timeout (section 2). `.status_code = 0`, plus `.method`, `.url`, `.seconds`, `.sent` |
| `AuthError` | `steamroller.tools.client` (defined in `.auth`) | `RuntimeError` | No valid token could be obtained: login failed, `rez` not on `PATH`, auth server unreachable during `verify`, or `API_AUTH_INTERACTIVE=0` with no usable token |
| `LoginCanceledError` | `steamroller.tools.client` (`.auth`) | `AuthError` | The user closed the login dialog (`sra_login.py` exit code 2) |

Things to know:
- Message format of `ApiError`: `HTTP <code>: <message>`, where `<message>` is
  the JSON `error` field, else the raw body.
- `X-Request-Id`: when an error response (not 404 / 409) carries this header,
  the message ends with `(request_id <id>)`. For a publish, this is the id of
  its publish log row: pass it to `PublishLogClient.get(request_id)`.
  `NotFoundError` and `ConflictError` messages never include it.
- `AuthError` is **not** an `ApiError`: `except ApiError` does not catch it.
- `ApiTimeoutError.sent`: `False` = the connection was never made, nothing
  reached the API, safe to retry. `True` = the request was sent; for a write
  the publish may have been committed: check (e.g. the publish log) before
  sending it again.
- A refused connection (not a timeout) is not wrapped: `requests.ConnectionError`
  propagates. GETs reopen the kept-alive session once on `ConnectionError`
  before giving up.
- GETs are retried up to 3 times on a 5xx answer (sleep 0.3 s, 0.6 s). Writes
  are never retried.
- Some methods raise `ValueError` / `TypeError` before any request: unknown
  `kind` in `ShotgridLinkClient` and `ResourceClient.get_version_files`, wrong
  version type in a `model_compatibility` list (section 7).

```python
from steamroller.tools.client import ApiError, NotFoundError, AuthError
from steamroller.tools.client.http import ApiTimeoutError

try:
    result = pub.publish_shading(reps, **payload)
except ApiTimeoutError as e:
    if e.sent:
        ...   # may be committed: check before retrying
except ApiError as e:
    print(e.status_code, e)   # message may end with "(request_id ...)"
```

---

## 4. Authentication (`auth.py`)

Opt-in: nothing changes until `API_AUTH_ENABLED` is on. Then, for every
request (`ApiClient._send_once`):

1. Read the token from `SRA_TOKEN_FILE` and send `Authorization: Bearer <token>`.
2. On HTTP 401, call `auth.login(rejected=token)` and send the request **once**
   more with the new token. This is also done for writes: the API rejected
   the request before handling it.
3. If the response carries `Authorization: Bearer <token>` (a refreshed
   token) that differs from the cached one, write it to the token file
   (write + rename, so no reader sees half a token).

`login()` holds a process-wide lock: threads that get a 401 together wait for
the first login and reuse its token. When `API_AUTH_INTERACTIVE` is off it
raises `AuthError` instead of opening a login.

The login itself (`run_login()`) never imports `lib_sra_auth` (it needs Python
3.13 and a Qt event loop). It runs a subprocess:

```
rez env lib_sra_auth python-3.13 -- python <package>/bin/sra_login.py <auth_url> <token_file>
```

`bin/sra_login.py` lets `lib_sra_auth` verify the cached token, opens the
Google login only when it is missing or invalid, caches the token and prints
it. Exit codes: `0` token printed, `2` canceled (`LoginCanceledError`), other =
failure (`AuthError` with the end of stderr). On Windows the subprocess is
started with `CREATE_NO_WINDOW`.

Helpers for tools:

| Call | Use |
|---|---|
| `auth.ensure_token()` | At tool start: returns `None` when auth is off; verifies the cached token with the auth server (`POST <SRA_AUTH_URL>/api/auth/verifyToken`), stores a refreshed one, logs in when it is invalid. If the auth server cannot be reached, returns the cached token as is |
| `auth.enabled()` / `auth.interactive()` | Read the two switches |
| `auth.token_file()` / `auth.read_token()` | Where the token is / the cached token (or `None`) |
| `python -m steamroller.tools.client.login` | Log in ahead of time (e.g. before headless jobs with `API_AUTH_INTERACTIVE=0`). Exit 1 and message on stderr on `AuthError` |

`UserClient.me()` tells who the API sees for the current token
(see [`SETUP_STEPS.md`](../SETUP_STEPS.md) step 3).

---

## 5. Client catalog

Everything below is importable from `steamroller.tools.client`. All clients
subclass `ApiClient`.

| Class | Module | Purpose |
|---|---|---|
| `ApiClient` | `http` | Base class: `from_env`, base URL, auth, timeouts, errors |
| `HealthClient`, `HealthStatus` | `health_client` | Is the API reachable (never raises) |
| `PublishClient` | `publish_client` | Every publish, its dry run and verify helpers |
| `AssetClient` | `asset_client` | Assets: get / get-or-create / update / delete, projects, tags |
| `VariantClient` | `variant_client` | Variants and variant versions, version status, composition |
| `ModelClient`, `ModelRepresentationClient` | `model_client`, `model_representation_client` | Model branch rows and versions |
| `LookClient`, `LookVariantClient`, `LookRepresentationClient` | `look_*_client` | Look branch rows, versions, compatibility reads |
| `TextureClient` | `texture_client` | Texture maps: lookup / check of file paths, versions |
| `TextureSetClient` | `texture_set_client` | Texture sets and bindings (read side), asset shading payloads |
| `LightClient`, `LightVariantClient` | `light_client`, `light_variant_client` | Light branch rows and versions |
| `MotionClient` | `motion_client` | Motion tracks of assets and assemblies |
| `ResourceClient` | `resource_client` | Files (`resource` rows): lookup by path, files of a version |
| `CompatibilityClient` | `compatibility_client` | Manual model/look, look/texture, model/light links |
| `AssemblyClient` | `assembly_client` | Assemblies: get-or-create, recipe items, status, tags, where-used |
| `EpisodeClient`, `SequenceClient`, `ShotClient` | `shot_client` | Editorial chain, recipes, per-variant tracks, where-used |
| `ShotgridLinkClient` | `shotgrid_link_client` | ShotGrid ids of versions, entities and files |
| `PublishLogClient`, `PublishLogEntry` | `publish_log_client` | Read the publish log |
| `AssetTypeClient`, `AssetType` | `asset_type_client` | Asset type definitions |
| `LibraryClient`, `Library` | `library_client` | Libraries (`root_path`), ledger, access (admin) |
| `ProjectClient`, `Project` | `project_client` | Projects, members (admin) |
| `UserClient` | `user_client` | Users, `me()`, access rows (admin) |
| `AdminClient` | `admin_client` | ShotGrid sync passes (admin) |
| `AssetLibraryClient`, `AssetLibraryEntry` | `asset_library_client` | Catalog read-model of the asset library UI |
| `SummaryClient` | `summary_client` | Variant summary aggregate endpoint |
| `AssetSummary` (+ `VariantSummary`, `ModelSummary`, ... `Compatible*Version`) | `asset_summary` | Read-only asset tree facade |
| `AssemblySummary` (+ variant / version / item / motion views) | `assembly_summary` | Read-only assembly tree facade |
| `ShotSummary` (+ variant / version / track views) | `shot_summary` | Read-only shot tree facade |
| `SequenceSummary` (+ variant / version / track views) | `sequence_summary` | Read-only sequence tree facade |
| `LookShading`, `RepresentationShading` | `shading_views` | Shading of one look version, one call |
| `AssetTextureSets`, `RepresentationTextureSets`, `TextureSetView`, `TextureMap`, `TextureTile`, `MaterialFile`, `BindingView` | `texture_set_views` | Texture sets of an asset per representation, one call |

Also exported: the functions `texture_identity_from_path`,
`texture_tile_from_filename`, the tuples `VERSION_KINDS`, `ENTITY_KINDS`,
`SHARED_KINDS`, and the model dataclasses.

Export gaps (checked against `__init__.py`):
- `PublishLogClient` and `PublishLogEntry` are imported in `__init__.py` but
  missing from `__all__`. `from steamroller.tools.client import PublishLogClient`
  works; `from steamroller.tools.client import *` does not bring them.
- `ApiTimeoutError` is not imported in `__init__.py` at all: use
  `steamroller.tools.client.http`.
- `auth` helpers (`ensure_token`, ...) are reached as
  `from steamroller.tools.client import auth`.

---

## 6. Main methods by area

Signatures are shortened: `...` stands for optional keyword arguments.

### 6.1 Identity before a publish

| Method | Returns |
|---|---|
| `AssetClient.get_or_create_asset(name, library, project_id=None, ...)` | `(Asset, created)`. A new asset is EMPTY (no variant, no version) and linked to `project_id`. An existing one is returned unchanged. Needs `publisher` in `project_id`. `ConflictError` when an assembly of the library has that name |
| `AssemblyClient.get_or_create(name, library, project_id=None, ...)` | `(dict, created)`, same rules. `ConflictError` when an asset of the library has that name |
| `AssetClient.get_asset_by_name(name, library)` / `AssemblyClient.get_by_name(name, library)` | Identity is `(library, name)`; each accepts a name or an id |
| `LibraryClient.get_by_name(name)` | `Library` with `.id`, `.root_path` |
| `ProjectClient.get_by_name(name)` | `Project` |

Use them to know the id / uuid before exporting, then publish with
`asset_id=` / `assembly_id=`.

### 6.2 Publishing (`PublishClient`)

Each publish is ONE `POST /asset-database/publish/<kind>` call. The server
resolves-or-creates the whole branch and creates a version at each level it
touches. Resource lists are `[{"path", "type", "data"}]`. Arguments that are
`None` are dropped so the server applies its defaults.

| Publish | Dry run | Read-back helpers | Bumps the variant version? |
|---|---|---|---|
| `publish_model(*, project_id=None, ...)` (one representation; one or several LODs via `lods=`) | `validate_model(**kw)` | — | yes |
| `publish_models(representations, *, dry_run=False, **shared)` | `dry_run=True` | `publish_models_verify`, `publish_models_report` | yes |
| `publish_look(*, project_id=None, model_compatibility=None, ...)` | `validate_look(**kw)` | — | yes |
| `publish_looks(representations, *, dry_run=False, **shared)` | `dry_run=True` | `publish_looks_verify`, `publish_looks_report` | yes |
| `publish_shading(representations, *, variant_resources, look_resources, look_variant_resources, model_compatibility=None, compatible_with_previous=None, dry_run=False, **shared)` | `validate_shading(representations, **kw)` | `publish_shading_verify`, `publish_shading_report` | yes |
| `publish_rig(*, project_id=None, ...)` | `validate_rig(**kw)` | — | yes |
| `publish_light(*, project_id=None, model_compatibility=None, ...)` | `validate_light(**kw)` | — | yes |
| `publish_motion(*, project_id=None, motion_name, motion_resources, ...)` | `validate_motion(**kw)` | — | no (sibling of the variant) |
| `publish_assembly_motion(*, project_id=None, assembly_name, motion_name, motion_resources, ...)` | `validate_assembly_motion(**kw)` | — | no |
| `publish_assembly(items, *, dry_run=False, **shared)` | `validate_assembly(items=None, **shared)` | `publish_assembly_verify` | new assembly variant version |
| `publish_shot(items, *, dry_run=False, **shared)` | `validate_shot(items=None, **shared)` | `publish_shot_verify` | new shot variant version |
| `publish_shot_camera` / `_light` / `_layout` / `_previs` (keyword-only) | `validate_shot_camera` / `_light` / `_layout` / `_previs` | `publish_shot_camera_verify(result, camera_resources)` and the same for light / layout / previs | no (per-variant tracks) |
| `publish_sequence(items, *, dry_run=False, **shared)` | `validate_sequence(items=None, **shared)` | `publish_sequence_verify` | new sequence variant version |
| `publish_sequence_camera` / `_light` / `_layout` / `_previs` | `validate_sequence_camera` / ... | `publish_sequence_camera_verify` / ... | no |

Rules, from the docstrings and code of `publish_client.py`:

- **`project_id` is optional for assets and assemblies.** Left out (or `None`)
  in the model / models / look / looks / shading / rig / light / motion /
  assembly / assembly-motion publishes, the server publishes into the shared
  project (`AUTHZ_SHARED_PROJECT`, `public`) or, when that is unset, the
  project with `sg_id = -1`; it refuses when neither exists. You still need
  `publisher` there. The same default applies when creating an asset or
  assembly outside a publish (`create_asset`, `get_or_create_asset`,
  `AssemblyClient.get_or_create`): without any default project only a global
  admin may create one. Shot and
  sequence publishes always need `project_id`.

- **One call, one transaction.** A publish (and especially `publish_shading`:
  USDs + binding + changed texture maps + changed texture sets) is sent as one
  request. Do not split a session into several calls. See
  [`MATERIALS_AND_TEXTURES.md`](../../../api_database/docs/MATERIALS_AND_TEXTURES.md).
- **Dry run.** `validate_*` / `dry_run=True` posts to `.../<kind>/validate` and
  writes nothing. For `publish_shading` the server runs the real publish in a
  transaction it rolls back: same errors, same result shape plus
  `dry_run: True` (its ids do not exist afterwards). For the others the
  docstrings say they resolve what exists and report the next version per
  level; per-item errors of assembly / shot / sequence are reported inline.
- **Verify / report.** `*_verify(result, shared, items_or_representations)`
  reads back what landed and returns `True` or the FIRST expected resource /
  item dict that is missing or different. `*_report(...)` prints the tree with
  ids and versions and `[PASS]` / `[FAIL]` per resource, and returns the same
  value. The assembly / shot / sequence verifies also flag extra items not in
  the recipe. They make extra GET calls through `ResourceClient` /
  `ShotClient` / `SequenceClient` / `AssemblyClient`.
- **Recipes are complete.** Assembly, shot and sequence publishes take the
  whole recipe (`items`); nothing is carried forward. Item spec: see the
  `publish_assembly` docstring and [`ASSEMBLIES.md`](../../../api_database/docs/ASSEMBLIES.md).
- **Tracks** (`tracks=` in `publish_shot` / `publish_sequence`) record which
  track versions a recipe version was built from; only what is named is linked.
- **Compatibility.** `model_compatibility` (look, shading, light) accepts
  version numbers or version objects (section 7). `compatible_with_previous`:
  `None` (default) inherits nothing, `True` inherits the previous links with
  their verdicts, `False` inherits them marked `incompatible`. Details:
  [`COMPATIBILITY_GUIDE.md`](../../../api_database/docs/COMPATIBILITY_GUIDE.md).
- **ShotGrid ids** can be sent with the publish: `sg_version_id` (the SG
  Version of the task version: model_version, look_version, rig_version,
  light_version, or the entry version of motion / assembly / shot / sequence
  publishes), plus `representation_sg_version_id`, `representation_sg_id`,
  `variant_sg_id`, `variant_sg_version_id`, `look_variant_sg_*` where the
  signature has them. In `publish_shading` each representation entry may carry
  `sg_id`, `sg_version_id`, `binding_sg_*`, `textures_sg_*`, `material_sg_*`.
  After a publish, `ShotgridLinkClient` (6.9) sets them instead.
- `status` defaults to `"wip"`. `representation_name` defaults to `"hero"` in
  `publish_model` / `publish_look`; shot / sequence variant and track names
  default to `"main"`; `look_variant_name` / `light_variant_name` to
  `"default"`.

### 6.3 Read views

| Entry point | One-line purpose |
|---|---|
| `AssetSummary(name, library, base_url=None)` | Lazy asset tree: variants, model / look / light branches, compatibility, `next_*_versions(...)` helpers to build publish paths. See [`ASSET_SUMMARY.md`](ASSET_SUMMARY.md) |
| `LookShading.fetch(asset, library, variant="default", look_variant="default", look_variant_version=None, base_url=None)` | ONE call. `.representation("hero")` -> `RepresentationShading` with `.binding`, `.texture_sets`, `.texture_set(name)`, `.maps`, `.tiles_of(set)`, `.maps_of(set)`, `.tiles_of_map(name)`, `.next_version(map)`, `.next_texture_set_version(set)` |
| `AssetTextureSets.fetch(asset, library, variant=None, look_variant=None, representation_type=None, base_url=None, look_variant_version=None)` | ONE call. Texture sets of every look representation; `.representation(look_variant, type)`, `.texture_sets()`, `.textures()`, `.maps()`, `.outdated()`. With `look_variant_version=N`, the state pinned by that release |
| `AssemblySummary(name, library, base_url=None)` | Lazy assembly tree: variants, versions, recipe items (`.asset()` / `.assembly()` cross over to the member's facade), motions |
| `ShotSummary(shot, project=None, sequence=None, episode=None, ...)` | Lazy shot tree: cut, variants, recipe versions, per-variant cameras / lights / layouts / previses |
| `SequenceSummary(sequence, project=None, episode=None, ...)` | Same, one editorial level up (no cut) |
| `SummaryClient.get_variant_summary(asset_name, library, variant_name, variant_version=None)` | Aggregate summary dict of one variant, or `None` |

The `*Summary` facades are "Active-Record" style: each accessor makes its
HTTP call when touched. `AssetSummary(...)` does one call in its constructor;
`.exists` is `False` when the asset is not found. The module docstrings of
`assembly_summary.py`, `shot_summary.py` and `sequence_summary.py` hold the
full navigation map.

### 6.4 Textures (`TextureClient`)

| Method | Purpose |
|---|---|
| `lookup_path(path)` / `lookup_paths(paths)` | Is this exact path registered as a texture file? `None` or a dict (`resource`, `texture`, `udim`, `texture_version`, `latest_version`, `is_latest`, ..., `asset`). `lookup_paths` = one POST for many paths |
| `check_path(path, library, asset, variant, look_variant, representation_type=None, texture_set=None, name=None, texture_sets=None)` | What publishing this file would mean. At most two calls (one if `texture_sets`, an `AssetTextureSets` already fetched, is passed) |
| `check_paths(paths, library, asset, variant, look_variant, ...)` | Same for many files, two calls in total |
| `texture_tile_from_filename(path)` | `body_diffuse.1002.exr` -> `{"name", "udim", "ext"}` (pure, no call) |
| `texture_identity_from_path(path)` | Parses `.../<asset>/<variant>/looks/<look_variant>/<rep>/textures/<name>/v###/<file>` (pure, no call) |

`check_path` result keys: `status`, `path`, `identity`, `texture`,
`candidates`, `latest_version`, `next_version`, `tile_exists`,
`in_texture_set`, `lookup`. Statuses:

| `status` | Meaning |
|---|---|
| `published` | That exact path is already a file of a texture map; it is reused (`lookup` says where) |
| `new_version` | The map exists, this file is not registered: a publish creates `next_version` of the whole map. `tile_exists` = the latest version already has that UDIM |
| `new_texture` | The map does not exist there: a publish creates it at v001 |
| `asset_not_found` | The asset is not in the library |
| `unknown` | No map name: not given and not readable from the file name |

The context comes only from the arguments; the folders of `path` are not
used. `texture_set` never changes the status, it only fills `in_texture_set`.

### 6.5 Files (`ResourceClient`)

| Method | Purpose |
|---|---|
| `get_version_files(version_id, kind="asset")` | Every file a published version needs, transitively. `kind`: `asset` / `variant-version` / `assembly` / `assembly-variant-version` (other values: `ValueError`). Returns `{kind, version_id, count, hidden_members, files: [{resource_id, path, type, sources}]}` |
| `lookup_by_path(path, suffix=False)` | Resource rows at `path`, each with `published_in: [{kind, version_id}]`. `suffix=True` matches paths ending with `path` at a folder boundary |
| `is_published(path, suffix=False)` | `True` when a resource at `path` belongs to a published version |
| `get_resources_by_<level>_version(id)` | Files of one version (variant, model, representation_model, look, look_variant, look_representation, texture, texture_set, binding, light, light_variant, motion, assembly_motion, assembly_variant) |
| `link_to_<level>_version(resource_id, version_id)`, `create_resource`, ... | Low-level writes; the publishes already do this |

### 6.6 Tags and statuses

| Method | Purpose |
|---|---|
| `AssetClient.get_asset_tags(id)` / `set_asset_tags(id, tags)` | Read / REPLACE an asset's tags (lowercased, `a-z 0-9 _`) |
| `AssemblyClient.get_tags(id)` / `set_tags(id, tags)` | Same for assemblies |
| `AssetClient.list_tags()` | `[{"name", "assets", "assemblies"}]` |
| `AssetClient.rename_tag(name, new_name)` | Global admins. `ConflictError` (409) if `new_name` exists |
| `AssetClient.delete_tag(name)` | Global admins. Removes it everywhere; cannot be undone |
| `VariantClient.set_variant_version_status(version_id, status)` | Needs `supervisor`; allowed values from `list_version_statuses()` |
| `AssemblyClient.set_variant_version_status(assembly_variant_version_id, status)` | Same for assembly variant versions |
| `AssemblyClient.where_used(variant_id=..., ... , transitive=True)` | Assembly variant versions that use an asset member (variant, variant_version, model_version, rig_version, look_variant_version) or a nested assembly. ONE kind of filter; rows carry `depth` |
| `ShotClient.where_used(...)` / `SequenceClient.where_used(...)` | Shot / sequence variant versions that reference an asset variant / variant version / assembly variant version |

### 6.7 Publish log (`PublishLogClient`)

```python
from steamroller.tools.client import PublishLogClient
log = PublishLogClient.from_env()
for e in log.history(entity="rockA", limit=10):
    print(e)                       # "<date> <outcome> <kind> rockA/default by <email>: ..."
entry = log.get(request_id)        # with request_body and resources
```

| Method | Purpose |
|---|---|
| `history(limit=50, **filters)` | Newest entries first |
| `page(limit=50, before=None, before_id=None, **filters)` | `{"items": [...], "next": cursor or None}` |
| `iter_all(page_size=200, **filters)` | All matching entries, page by page |
| `get(request_id)` | One entry by its `X-Request-Id` |

Filters: `entity`, `entity_type`, `entity_id`, `user` (email), `project_id`,
`library_id`, `kind`, `outcome`, `resource_id`, `since`, `until`, `backfill`,
and `resources=True` to add each entry's files. `PublishLogEntry` fields:
`request_id`, `created_at`, `outcome` (`committed` / `rejected` / `failed`),
`publish_kind`, `user_email`, `entity_type`, `entity_name`, `variant_name`,
`project_name`, `library_name`, `versions`, `resource_ids`, `error`,
`backfill`, `request_body`, `resources`, `raw`; helpers `versions_text()`,
`resources_text()`. See [`PUBLISH_LOG_GUIDE.md`](../../../api_database/docs/ops/PUBLISH_LOG_GUIDE.md).

### 6.8 Compatibility (`CompatibilityClient`)

`link_model_look`, `link_look_texture`, `link_model_light` (either side a
single value or a list; `status="compatible"` or `"incompatible"`) and
`unlink_model_look`, `unlink_look_texture`, `unlink_model_light` (back to
`unknown`). Ids or version objects. Reads: `ModelClient.get_compatible_looks`
/ `get_compatible_lights`, `LookClient.get_compatible_models` /
`get_compatible_textures`, `LightClient.get_compatible_models`,
`TextureClient.get_compatible_looks`.

### 6.9 ShotGrid links (`ShotgridLinkClient`)

Used by the ShotGrid process after a publish. `None` as an SG id clears the link.

| Method | Purpose |
|---|---|
| `set_version_sg_id(kind, version_id, sg_version_id)` | `kind` in `VERSION_KINDS`. `ConflictError` if another version of this kind holds the id |
| `get_version_by_sg_id(kind, sg_version_id)` | The version row; a LIST for `SHARED_KINDS` (`texture`, `texture-set`) |
| `set_entity_sg_id(kind, entity_id, sg_id)` | `kind` in `ENTITY_KINDS`. For `binding`, `entity_id` is the look_representation id |
| `get_entity_by_sg_id(kind, sg_id)` | The entity row; a LIST for `SHARED_KINDS` |
| `set_published_file_ids({resource_id: sg_published_file_id})` | All in one call, all or nothing (`NotFoundError` if any id is unknown) |
| `get_resources_by_published_file_id(id)` | Files linked to an SG PublishedFile |

An unknown `kind` raises `ValueError` before any request. The asset's own
`sg_id` is set with `AssetClient.update_asset(asset_id, sg_id=...)`.

### 6.10 People, projects, libraries, admin

`UserClient`, `ProjectClient`, `LibraryClient` and `AdminClient` back the
`assetdb_manager` CLI; use the CLI ([`README.md`](../README.md)) unless a
script needs them. Methods marked "ADMINS ONLY" in their docstrings answer
`ApiError` 403 to other callers. Useful in scripts:

- `UserClient.me()` -> `{"email", "user_id", "admin", "authz_mode", "projects"}`
  (`email` is `None` without `API_AUTH_ENABLED=1`).
- `LibraryClient.get_published_versions(library_id, project_id=None, branch=None, ...)`:
  publication ledger of a library, newest first.
- `AdminClient.sync_shotgrid(dry_run=True, ...)`: `dry_run` defaults to `True`.

Roles (`viewer` / `publisher` / `supervisor` / admin) are described in
[`PERMISSIONS.md`](../../../api_database/docs/ops/PERMISSIONS.md).

### 6.11 Health

```python
from steamroller.tools.client import HealthClient
status = HealthClient.from_env().check(timeout=5.0)   # HealthStatus(ok, status, service, error)
HealthClient.from_env().is_healthy()                  # bool
```

`check()` never raises: connection errors, timeouts and bad answers end up in
`HealthStatus.error`. It calls `GET <base_url>/asset-database/` without auth.

---

## 7. Domain rules

Most rules are enforced by the API; the client docstrings state them and a
few are checked client-side.

| Rule | Where it shows in the client |
|---|---|
| Paths are relative, start with the library `root_path`, use `/` | `publish_shading` docstring; `get_version_files` paths start with the library root |
| Names of texture maps, texture sets and tags: `a-z`, `0-9`, `_` only | `publish_shading`, `set_asset_tags` docstrings |
| A texture map holds all its UDIM tiles, versioned together: send every tile of the new version; changing one tile versions up the whole map | `publish_shading`, `check_path` (`new_version` = whole map) |
| UDIM read from the file name `<name>.<udim>.<ext>` when not given | `texture_tile_from_filename`, `publish_shading` |
| Each published representation in `publish_shading` gets a NEW binding version; `binding_resources` is required | `publish_shading` docstring; `next_shading_versions` returns `binding` "always versioned up" |
| Texture sets: a new name starts at v1; `textures` omitted = maps of the previous version | `publish_shading` docstring |
| Asset and variant must exist before `publish_shading` (publish the model first) | `publish_shading` docstring |
| Asset / assembly identity is `(library, name)`; an asset and an assembly of one library cannot share a name | `get_asset_by_name`, `get_or_create_*` (`ConflictError`) |
| `model_compatibility` items: int, `*Version` dataclass, summary view (`.raw`/`.version`) or dict with `version`; a version of another branch (e.g. a `LookVersion`) raises `TypeError`; a `bool` raises `TypeError` | `_version_numbers` in `publish_client.py` |

Full rules: [`MATERIALS_AND_TEXTURES.md`](../../../api_database/docs/MATERIALS_AND_TEXTURES.md).

---

## 8. Tests

| File | What it covers |
|---|---|
| `tests/test_http_timeout.py` | `ApiClient` timeouts: `ApiTimeoutError` and its `sent` flag, against a local socket that never answers (no API) |
| `tests/test_permissions_cli.py` | `assetdb_manager` people / project / library commands (`admin_cli`, `permissions_cli`) with faked clients (no API) |

Run from the package folder (`client_database/9.9.99_dev`); each test adds
`../python` to `sys.path` itself:

```bash
python tests/test_http_timeout.py -v
python tests/test_permissions_cli.py -v

# with the rez Python 3.7
D:/steamroller_pipeline/packages/python/python/3.7/bin/python.exe tests/test_http_timeout.py -v
```

Both pass under Python 3.7.9. There are no tests of the publish or read
clients in this package.
