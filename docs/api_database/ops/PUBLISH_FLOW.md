# Publish flow — the operator's view

**What this is about:** what happens, step by step, when a tool publishes into
the asset database, so that a failed, slow or surprising publish can be read
from the answer, the logs and the data.

**When you need it:** a user says "my publish failed / hung / went into the
wrong project"; you need to know what a publish wrote; you are adding a check
to the publish path.

Written from the code on 2026-12-15 (`app/routes/publish.py`,
`core_database/publish_services/publish_service.py`, `app/publish_log.py`,
`core_database/connection.py`). Domain rules: `docs/MATERIALS_AND_TEXTURES.md`,
`docs/COMPATIBILITY_GUIDE.md`, `docs/ASSEMBLIES.md`, `docs/SHOT_DESIGN.md`,
`docs/SEQUENCE_DESIGN.md`. The client side: `client_database/docs/CLIENT_API.md`.

## Open questions

- Which publish kinds are in real use today, and from which tools
  (`tool_publisher`, Maya, Blender, Unreal)? The example scripts exercise all of
  them (table at the end); production use is not recorded anywhere.
- Is there a tool that writes publish rows outside the API (SQL directly)? It
  would bypass every check below and leave no publish log row.
- What the version statuses mean to the studio and who moves a version from
  one to the next: see "Version status" below. The code only stores them.
- `core_database/publish_services/README.md` (Spanish) describes services that
  no longer exist (`PublishLodVersionService`, `AddLodVersionService`). Replace
  it with a pointer here, or rewrite it in English.

## The shape of every publish

```
client  validate_*()  ->  POST /asset-database/publish/<kind>/validate   dry run, never logged
client  publish_*()   ->  POST /asset-database/publish/<kind>            one transaction, logged
```

`<kind>`: `model`, `models`, `look`, `looks`, `shading`, `rig`, `light`,
`motion`, `assembly`, `assembly-motion`, `shot`, `shot-camera`, `shot-light`,
`shot-layout`, `shot-previs`, `sequence`, `sequence-camera`, `sequence-light`,
`sequence-layout`, `sequence-previs`. Every one is a single request: the client
never splits a publish into several calls.

A publish **never writes files**. The tool has already written them to the
storage; the publish records their paths. If the tool records a path it never
wrote, the database points at nothing (see `../MULTI_SITE_STORAGE.md` section 5).

## Step by step

### 1. Before the transaction (`routes/publish.py` `_body()`)

| Step | What happens | Failure |
|---|---|---|
| Request id | Every publish request gets an id, returned as `X-Request-Id` and printed in the log lines and in the client's error messages | — |
| Who published | With a verified SRA token, the token's user replaces the body's `user_id` for the audit columns (`created_by`) | `401` / `503` from `app/auth.py` (see [PERMISSIONS.md](PERMISSIONS.md)) |
| Old field | `belongs_project_id` (removed by migration 008) is dropped with a warning | — |
| Project | No `project_id` in the body: the shared project (`AUTHZ_SHARED_PROJECT`, `public`) is used when there is one | — |
| Permission | The caller needs `publisher` in that project | `403` in `AUTHZ_MODE=enforce`; a `would deny` warning in `log` |

### 2. Inside the transaction (`PublishService.publish_<kind>`)

The route opens `unit_of_work()`: everything below commits together or rolls
back together. Every API connection carries Postgres session timeouts
(`DB_LOCK_TIMEOUT` 60 s, `DB_STATEMENT_TIMEOUT` 120 s,
`DB_IDLE_IN_TRANSACTION_TIMEOUT` 120 s): a publish stuck on any of them is
cancelled and rolled back.

1. **Payload checks first.** Required parts (e.g. `variant_resources` for every
   model / look / rig / light publish; for shading also `look_resources`,
   `look_variant_resources` and `binding_resources` per representation),
   names (`a-z 0-9 _` for texture maps and texture sets), UDIM tiles.
   Nothing is read or written for a bad payload: `400`.
2. **Resolve or create the root entity**, asset / assembly / shot / sequence.
   Identity is `(library, name)`, also by `*_id` or `*_sg_id`. Creating one
   needs `library_id`; an existing one cannot be moved to another library by a
   publish (`400`). An asset and an assembly of one library cannot share a
   name. `publish_shading` never creates: the asset and the variant must exist
   (publish the model first).
3. **Lock the entity.** A transaction-scoped advisory lock per entity
   (`PublishService._lock`; per name while creating a new one). A second
   publish of the same entity waits here until the first commits or rolls
   back, then reads the new latest version. Publishes of different entities do
   not wait for each other. Locks are always taken down the hierarchy, so they
   cannot deadlock. A wait longer than `DB_LOCK_TIMEOUT` fails the publish.
4. **Library and paths.** The entity must have a library (every version
   records `published_library_id`). Shading and assembly publishes check that
   every path is relative, uses `/` and starts with the library `root_path`
   (`_check_paths`); the other kinds record the paths as sent.
5. **Project link.** The entity is linked to `project_id` (`asset_project` /
   `assembly_project`) if it is not yet: publishing into a project shares the
   entity with it.
6. **New versions.** Each level the publish touches gets `latest + 1`, with
   `status` from the body, `published_project_id` = `project_id` and
   `published_library_id` = the entity's library. Those two are snapshots: a
   later move of the asset does not rewrite them.
7. **Files.** Each resource in the body becomes a NEW `resource.resource` row
   (`path`, `type`, `data`) linked to its version by a `*_resource` junction.
   Rows are not deduplicated by path: the same path may appear in several
   rows. LODs are resources of the representation_model_version with
   `{"lod": n}` in `data`; UDIM tiles carry `{"udim": n}`.
8. **Composition.** The new `variant_version` pins one model, rig, look per
   look and light per light. What this publish did not touch is **carried
   forward** from the previous variant_version (`_write_composition`). Recipes
   (assembly, shot, sequence) are the opposite: nothing is carried forward,
   the body lists the whole recipe.
9. **Compatibility.** Look, shading and light publishes link the new version
   to model versions (`model_compatibility`) or inherit the previous version's
   links (`compatible_with_previous`); see `docs/COMPATIBILITY_GUIDE.md`.
10. **ShotGrid ids** sent with the publish (`sg_version_id`, `*_sg_id`) are
    stored on the new rows; a taken id fails the whole publish (`400`).

### 3. After the service call, still inside the transaction (`_LibraryChecked`)

| Check | Failure |
|---|---|
| The caller is not hidden from the destination library (`library_user` role `none`, 005) | `403` in enforce |
| The project may publish into that library (`library.library_project`, 004) | `403` in enforce (`AUTHZ_LIBRARY_MODE`) |
| Every member a recipe places (assembly / shot / sequence items) is one the caller may read | `403` in enforce |
| The `committed` row of the publish log is written (`audit.publish_event`, 010) | A failure to write it fails the publish |

Because these run after the writes, a refused publish has done all its work
and is then rolled back: it costs the same time as a successful one.

### 4. The answer

| Answer | Meaning | Publish log row |
|---|---|---|
| `201` + JSON | Committed: the ids and version numbers created | `committed`, written in the transaction |
| `400` `{"error"}` | A `ValueError` of the service: payload, identity, library, path, ShotGrid id | `rejected`, written after the rollback |
| `403` | Permissions (step 1 or 3) | `rejected` |
| `500` `{"error"}` | Anything else: a database error, a lock / statement timeout, a bug. The text is the exception's | `failed` |

Without migration 010 the publish still works and the API logs `publish log
skipped: audit.publish_event is missing (apply migration 010)` (rechecked every
60 s).

## Dry runs: what `validate_*` proves

| Kind | What the `/validate` route does |
|---|---|
| `shading` | Runs the **real publish** in a transaction that is always rolled back (`dry_run()`): same checks, same errors, same answer shape plus `dry_run: true` |
| every other kind | Resolves what exists and reports the next version number at each level; per-item errors of assembly / shot / sequence recipes are reported inline. It does **not** run the writes, so a database guard or a check that only happens while writing can still fail the real publish |

The library and member checks of step 3 run for the `/validate` routes too.
The dry runs are never written to the publish log.

## Version status

Every version row has a `status` (`varchar(50)`, no default in the schema).

| Value | Description in `type.version_status` (migration 007) |
|---|---|
| `wip` | Work in progress (default of the publishes) |
| `review` | Waiting for the supervisor |
| `approved` | Approved by the supervisor |
| `published` | Released for use downstream |
| `deprecated` | Kept for history, do not use |

What the code does with it, and nothing more:

- **On publish** the client sends `status` (`"wip"` by default in every
  `PublishClient.publish_*`) and the API writes it on every version the publish
  creates. It is **not** checked against `type.version_status`.
- **Afterwards** only `version.variant_version.status` and
  `version.assembly_variant_version.status` can be changed:
  `PUT /variant-versions/<id>` / `PUT /assembly-variant-versions/<id>` with
  `{"status"}`, by a `supervisor` of the entity's project, to a value of
  `type.version_status` (`400` otherwise, `503` before 007). The Asset Library
  does it from Details -> Versions.
- **Shown** in the Asset Library: the card shows the status of the latest
  variant version, and the grid filters by it.
- **Never read for behaviour**: no query hides `deprecated` versions, picks
  `approved` ones or blocks anything by status. Latest always means the highest
  version number.
- A new value needs only an `INSERT INTO type.version_status`; there is no
  foreign key on purpose (old rows may hold other values).

## What a shading publish writes

One `POST /publish/shading` (`replicate_cube_publishes/004_publish_default_look.py`):

- Always: a new `variant_version`, `look_version`, `look_variant_version`, each
  with its file (`variant_resources`, `look_resources`,
  `look_variant_resources`).
- Per representation in the body: a new `look_representation_version` and a
  new `binding_version` (the binding is regenerated in every shading
  publish). Representations not in the body are carried forward.
- Per texture map in `textures` (only the new or changed ones): a new
  `texture_version` holding **all** its UDIM tiles, one `resource` per tile,
  linked as compatible with the new `look_version`.
- Per texture set in `texture_sets`: a new `texture_set_version` with its
  material file(s), pinning the map versions it uses
  (`texture_set_version_texture_link`).
- The binding pins one `texture_set_version` per texture set
  (`binding_version_texture_set_link`).
- A session may send no maps and no texture sets: only the USDs and the
  binding change.

## Reading a publish back

1. **By request id**, from the user's error message or the tool's log:
   `PublishLogClient.from_env().get("<request_id>")`, or the Asset Library
   History, or SQL. See [PUBLISH_LOG_GUIDE.md](PUBLISH_LOG_GUIDE.md).
2. **What the asset looks like now:** `AssetSummary(asset, library)`,
   `LookShading.fetch(...)`, `GET /summary/<library>/<asset>/<variant>`.
3. **SQL**, the latest variant versions of an asset:

```sql
SELECT v.version, v.status, v.published_project_id, v.published_library_id, v.created_by, v.created_at
  FROM version.variant_version v JOIN asset.variant va ON va.id = v.variant_id
  JOIN asset.asset a ON a.id = va.asset_id
 WHERE a.name = '<asset>' ORDER BY v.version DESC LIMIT 5;
```

4. **Every file a version needs:** `GET /variant-versions/<id>/files`.

## Example scripts per kind

All under `database_examples/.../examples/`. The canonical lifecycle is
`replicate_cube_publishes/` (`run_all.py --dry-run` validates every step).

| Kind | Example |
|---|---|
| `models` | `replicate_cube_publishes/001_publish_proxy_model.py`, `002_publish_models.py` |
| `model` | `test/publish_model.py` |
| `shading` | `replicate_cube_publishes/004_publish_default_look.py`, `010_publish_textures_default.py` |
| `looks` | `UnrealEngine_examples/posterPillar/002_publish_default_look.py` |
| `light` | `lights/001_publish_light.py`, `replicate_cube_publishes/013_publish_light.py` |
| `motion` | `motions/001_publish_motion.py`, `replicate_cube_publishes/014_publish_motion.py` |
| `assembly`, `assembly-motion` | `singleAssembly/` |
| `shot`, `shot-camera` (and light / layout / previs) | `singleShot/` |
| `sequence`, `sequence-camera` (and light / layout / previs) | `singleSequence/` |
| `look`, `rig` | none |
