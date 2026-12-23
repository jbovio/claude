# Database schema — the map

What the asset database holds, how its tables relate, and where to read the
exact definitions. This is the orientation guide; the single source of truth is
`database_GunicornDocker/core_database/migrations/001_baseline.sql` (its header
draws the full hierarchy) plus the migrations after it.

Numbers as of the 2026-11-04 baseline: 12 schemas, 115 tables, 89 plpgsql
functions, 191 triggers, 296 indexes. Migrations `002`-`010` add tables and
columns to those schemas and one more schema, `audit` (`010`): 13 in total.

## The schemas

| Schema | Tables | Holds |
|---|---|---|
| `"user"` | 1 (+ `user_global_role`, migration 003) | People. Filled by the ShotGrid user sync; the SRA token email is matched here. The name is a reserved word: **always quote it**. |
| `project` | 2 | Shows (`project`), membership + role per person (`project_user`, `source` manual/shotgrid since 002). |
| `type` | 1 (+ `tag`, `version_status`, 007) | `asset_type`: character, environment, prop...; `tag` (the tag vocabulary, lowercase); `version_status` (the allowed values of a version's `status`: wip, review, approved, published, deprecated). |
| `library` | 1 (+ `library_project`, 004; `library_user`, 005; `visibility`, 006) | Where files live: `root_path` is the container path of the storage root. `library_project` says which projects may publish into which library; `library_user` holds per-user exceptions (`none` hidden / `viewer` reads all, = member of a private library); `visibility` is `public` or `private`. |
| `asset` | 4 (+ `asset_tag`, 007) | `asset`, its `variant`s, `motion` (the MOTION track beside the variants), `asset_project` (M:N asset <-> project; since 008 the only record of an asset's projects, `belongs_project_id` dropped), `asset_tag` (M:N asset <-> `type.tag`). |
| `representation` | 10 | The non-versioned "containers" under a variant: `model`, `model_representation` (hero, proxy...), `rig`, `light`, `light_variant`, `look`, `look_variant`, `look_representation`, `texture` (a MAP), `texture_set`. |
| `version` | 53 | Every `*_version` stream, the `*_link` composition bridges and the compatibility tables. |
| `resource` | 26 | `resource` (one file: `path`, `data`, `sg_published_file_id`) and one `*_resource` junction table per version table. |
| `assembly` | 4 (+ `assembly_tag`, 007) | Versioned groupings of asset variants: `assembly`, `variant`, `motion`, `assembly_project` (only record of its projects since 008), `assembly_tag`. |
| `episode` / `sequence` / `shot` | 1 / 6 / 6 | Editorial: `episode -> sequence -> shot`, each sequence and shot with its `variant` and the tracks `camera`, `layout`, `light`, `previs`. |
| `audit` | 1 (migration 010) | `publish_event`: one append-only row per publish request (committed, rejected or failed). Triggers refuse `UPDATE`, `DELETE` and `TRUNCATE` unless the session sets `audit.allow_purge = 'on'` (only `_support_010/purge_before.sql` does). See [PUBLISH_LOG.md](PUBLISH_LOG.md). |

`asset.asset` and `assembly.assembly` also carry `is_public` (migration 009):
`true` when the entity is linked to the shared project
(`project.shared_project_name()`, `public`). Triggers on `asset_project` /
`assembly_project` keep it; it is a record only, never read for access (see
[PERMISSIONS.md](PERMISSIONS.md)).

## One pattern, repeated everywhere

Almost every entity follows the same shape, so once you know it you can read
any branch:

```
<entity>                       -- the thing with a name, non-versioned
  |- version.<entity>_version  -- numbered versions of it
       |- resource.<entity>_version_resource  -- which files belong to that version
             |- resource.resource             -- the file (path relative to library.root_path)
```

Every `version.*` table is `(id, uuid, <parent>_id NOT NULL, version, status,
published_project_id NOT NULL, published_library_id NOT NULL, audit columns,
UNIQUE(<parent>_id, version))`. `published_*` are **snapshots taken at publish
time**: moving the asset to another project or library later does not rewrite
them. BEFORE INSERT guards enforce both, which is why **publishing requires the
asset / assembly / shot / sequence to already have a library**.

Every `resource.*_resource` junction is `(id, uuid, resource_id, <version>_id,
audit, UNIQUE(resource_id, <version>_id))`.

Every table carries `created_at`, `updated_at`, `created_by`, `modified_by`
with an `updated_at` trigger (`public.set_updated_at()`); the one exception is
`type.asset_type` (`modified_at`). `created_by` / `modified_by` are user ids:
with authentication on, publishes record the token's user, not the client's.

ShotGrid ids are nullable everywhere (the database works without ShotGrid):
`sg_id` on every entity, `sg_version_id` on every version,
`sg_published_file_id` on `resource.resource`. Unique where set, except the
shared ones (texture / texture set, and the UDIM tiles of one map that share a
published file).

## The asset branch, top to bottom

```
asset.asset
 |- asset.variant                               (a model/look line of the asset)
 |   |- representation.model  -> version.model_version
 |   |    |- representation.model_representation (hero / proxy / card)
 |   |         -> version.representation_model_version   (LODs are resources here, {"lod": n} in resource.data)
 |   |- representation.rig    -> version.rig_version     (0..1 per variant)
 |   |- representation.light  -> version.light_version
 |   |    |- representation.light_variant (day / night) -> version.light_variant_version
 |   |- representation.look   -> version.look_version
 |        |- representation.look_variant (default / red) -> version.look_variant_version
 |             |- representation.look_representation (hero / proxy) -> version.look_representation_version
 |                  |- representation.texture      -> version.texture_version      (a MAP: all UDIM tiles = files of ONE version)
 |                  |- representation.texture_set  -> version.texture_set_version  (the material file(s); pins the maps it uses)
 |                  |- version.binding_version                                     (pins one texture_set_version per set)
 |- asset.motion -> version.motion_version
 |- asset.asset_project                          (which projects the asset belongs to)
```

`version.variant_version` is the **composition**: one row per published state
of the variant, pointing (through `variant_version_{model,rig,look,light}_version_link`)
at the model, rig, look and light versions that make it up. Every
`publish_shading` bumps variant + look + look_variant versions and regenerates
the binding. The domain rules (maps vs texture sets, path rules, names) are in
`docs/MATERIALS_AND_TEXTURES.md`.

## Three kinds of "links"

The `version` schema holds three families of relation tables; do not confuse
them.

| Family | Example | Meaning | Written by |
|---|---|---|---|
| Composition bridges `*_link` | `variant_version_model_version_link`, `texture_set_version_texture_link`, `binding_version_texture_set_link` | "this version is made of these versions" (carry-forward snapshots) | `publish_services/` in the same transaction as the publish |
| Compatibility `*_compatibility` | `model_version_look_version_compatibility` | "these two versions work together": row `true` works, `false` does not, no row = unknown | publish flags and `CompatibilityClient` (`docs/COMPATIBILITY*.md`) |
| Recipes `*_variant_item` | `assembly_variant_item`, `shot_variant_item`, `*_item_look` | one row per member instance of an assembly / shot / sequence (may nest another assembly) | the assembly / shot / sequence publishes |

## Assemblies, shots, sequences

Same mould as the asset branch:

```
assembly.assembly -> assembly.variant -> version.assembly_variant_version
                                            + version.assembly_variant_item (the recipe) + _item_look (looksets)
assembly.motion   -> version.assembly_motion_version

episode.episode -> sequence.sequence -> shot.shot
<shot|sequence>.variant -> version.<shot|sequence>_variant_version + *_variant_item / *_variant_item_look
<shot|sequence>.{camera,layout,light,previs} -> version.<..>_version
      linked to the variant version by version.<shot|sequence>_variant_version_<track>_version_link
```

Design and decisions: `docs/SHOT_DESIGN.md`, `docs/SEQUENCE_DESIGN.md`.

## Guards and functions you will meet

- `public.set_updated_at()` on every table.
- Publish guards (BEFORE INSERT on `version.*`): the entity must have a library;
  `published_project_id` must be one of the entity's projects.
- `asset.asset_project` orphan guard: the last project association of an asset
  cannot be deleted (TRUNCATE bypasses it; `reset_test_data.sql` relies on that).
- `delete_asset_cascade(asset_id)` / `validate_delete_asset_cascade(asset_id)`
  and the view `asset.orphaned_assets`: the supported way to remove an asset and
  everything under it; see [DATA_MAINTENANCE.md](DATA_MAINTENANCE.md).
- Consistency guards on the `_link` tables (a link may only point at versions of
  the same variant, etc.).

To list them on a live database:
```sql
SELECT n.nspname, p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
 WHERE n.nspname NOT IN ('pg_catalog','information_schema') ORDER BY 1,2;
SELECT event_object_schema, event_object_table, trigger_name FROM information_schema.triggers ORDER BY 1,2,3;
```

## Reading the real thing

- Hierarchy and reasoning: the header of `001_baseline.sql`; the step-by-step
  history in `migrations/_archive_pre_consolidation_2026-11-04/README.md`.
- Does a database have everything? `migrations/_support_status/migration_status.sql`
  (read-only).
- Schema-only dump for diffs: `pg_dump --schema-only -h <host> -U <user> <db>`;
  known harmless drifts of the sandbox (column order, one constraint name,
  PostgreSQL 16 vs 18 naming of NOT NULL) are listed in `migrations/README.md`.
- A picture: pgAdmin's ERD tool on the live database, or
  `pg_dump --schema-only` fed to any ERD generator. Consider committing a
  generated diagram under `docs/ops/img/` once the shape stabilises.

## Vocabulary

| Term | Means |
|---|---|
| entity | a named, non-versioned thing (asset, variant, look, texture set, shot...) |
| version stream | the `version.<x>_version` rows of one entity, numbered from 1 |
| resource | one file; `path` relative to `library.root_path`, `data` JSON for extras (`{"lod": 0}`) |
| library | a storage root; also the unit of the publish-permission rule |
| composition | a `variant_version` and the `_link` rows that say which versions make it |
| recipe | the `*_variant_item` rows of an assembly / shot / sequence |
| binding | the per-representation object that pins one texture set version per set |
| map | a texture whose UDIM tiles are the files of one version |
