---
name: step-layer-migration
description: "SUPERSEDED — asset.step layer replaced by a model/look branch redesign"
metadata: 
  node_type: memory
  type: project
  originSessionId: 958c55f1-20fe-41a3-b57c-49df501c1eaa
---

> **⚠️ SUPERSEDED (2026-06-22, later same day).** The `step` design below was
> abandoned. The user pivoted to a **two-branch redesign** (model + look).
>
> **MIGRATIONS CONSOLIDATED (2026-06-23):** the old `001`–`014` chain was deleted
> and `_consolidated_baseline.sql` was renamed to **`001_baseline.sql`** (the single
> applied migration). Verified faithful against a live `pg_dump --schema-only` of
> `asset_database` — object-for-object match (8 schemas, 27 tables, all indexes/
> triggers/functions). **The live DB is ALREADY on the model/look structure** (not the
> old step design). Only diff: legacy `public.*` tables (ApprovedProject, Asset,
> Category, Costume, Kit, Representation), intentionally excluded from the baseline.
> `_live_schema_dump.sql` = reference dump (regenerated 2026-06-23). README rewritten.
>
> Current source of truth = `migrations/001_baseline.sql`:
>
> ```
> asset.asset → asset.variant (id,uuid,name,type,asset_id) → version.variant_version
>   ├─ MODEL: representation.model → version.model_version
>   │     └─ representation.model_representation (name,type → proxy/hero) → version.representation_model_version
>   │          └─ asset.lod → version.lod_version
>   └─ LOOK:  representation.look → version.look_version
>         └─ representation.texture_representation (name,type) → version.texture_version
> ```
> Every table: audit cols + updated_at trigger, **no sg_id** in the new tree; each
> version.* has a `resource.*_resource` junction (resource.resource is the base).
> New schema `representation`. Names `asset.variant`/`asset.lod` (no `asset_` prefix).
> Only `variant_version` at variant level (NO asset_version). `representation.model`
> is UNIQUE(variant_id). Views (asset_library, publish_summary) + cascade functions
> intentionally omitted (need redesign).
> **Status:** SQL consolidated done + applied by user. **api/core code REBUILT** for the
> model/look schema (2026-06-22): deleted all step + old-hierarchy code; new repos under
> `repositories/representation/` (model, model_representation, look, texture_representation) +
> rebuilt version/resource repos + asset variant/lod; routes per entity + `resources.py`
> junctions (flat `/<level>-version-resources` via a helper); `publish_service.py` with
> `publish_model` / `publish_look` (route `/asset-database/publish/{model,look}`); app factory
> re-registered. Cascade delete (`delete_asset_cascade` / `validate_delete_asset_cascade`)
> REWRITTEN for model/look — added to `_consolidated_baseline.sql` section 11; apply to a
> live DB by running just those two `CREATE OR REPLACE FUNCTION` statements (no reset needed),
> then `assets.py` /full + validate-delete work. **Remaining gaps:** asset_library /
> publish_summary views still omitted; `test_cleanup_service` is stale. **client_database NOT yet
> updated** (still on the obsolete step structure) — that's the next phase. Verify by rebuilding
> the API image (core_database is COPY'd, not mounted): `docker compose up -d --build assetdatabase`.
> Publish flow: **by branch (model/look)**, proxy/hero via model_representation/texture_representation
> name+type. **client_database also REBUILT** (2026-06-22) for model/look: deleted
> step/representation/version/asset_library/publish_summary clients + step/representation/
> asset_tree/asset_summary/asset_version/publish_result models; new models (variant, model,
> look, lod) + clients (variant, model, model_representation, lod, look, texture_representation,
> resource junctions, asset CRUD-only); `publish_client` now just POSTs to `/publish/{model,look}`.
> `client_database/examples/*` left untouched (stale — user said leave them). The step notes
> below are history only.
>
> **Update (2026-06-22, later): asset.lod removed.** `asset.lod` / `version.lod_version` /
> `resource.lod_version_resource` were dropped. LODs are no longer their own rows — they're
> stored as **resources of the `representation_model_version`** (`resource.representation_model_version_resource`),
> with the LOD marked in `resource.data`, e.g. `{"lod": 0}` (the caller sets it). Done across:
> migrations `001_baseline.sql` (dropped tables + cascade no longer references lods);
> `publish_service.py` (`_link_lods` links lod resources to the rep version; no lod_version);
> deleted lod repos/routes/clients/models; `asset_summary` `LodSummary` now groups the rep
> version's resources by `data['lod']` (`ModelRepresentationSummary.lods()`). Migrations now
> live as `001_baseline.sql` + `002_variant_version_composition.sql` (composition: variant_version
> ↔ model/look version bridges + carry-forward snapshot, added in parallel — untouched here).
>
> **Update (model_version composition + `_link` naming).** New M2M
> `version.model_version_representation_model_version_link` records which
> representation_model_versions (hero vX, proxy vY) compose each model_version,
> written with **carry-forward** at publish (publish only hero → proxy carried from
> prev model_version). Convention: tables relating two VERSIONS get a `_link` suffix —
> renamed `variant_version_model_version`→`..._link` and `variant_version_look_version`→`..._link`
> (the `*_version_resource` junctions are version↔resource, NOT renamed). Applied via
> **`003_model_version_composition.sql`** (incremental: guarded renames + new table;
> 001/002 left append-only with old names → 003 renames them). Repos repointed to `_link`
> + new `ModelVersionRepresentationModelVersionRepository`; publish `_write_model_composition`;
> route `GET /model-versions/<id>/composition`; client `ModelClient.get_version_composition`
> + asset_summary `ModelVersionView.composition()` → `[ComposedRepresentationVersion]`.

---

A new **`step`** level (model/look/rig) was inserted into the schema hierarchy:
`asset → variant → STEP → representation → lod`. As of 2026-06-22 the **SQL is
done and applied**, but the **application code is NOT updated** (will break at
runtime until phase 2).

**SQL delivered** (migrations dir: `api_database/database_GunicornDocker/core_database/migrations/`):
- `014_asset_step.sql` — the append-only migration (renumbered from 013 to avoid a
  collision with `013_fix_delete_cascade_project_guard.sql`; folds in that file's
  orphan-project guard `set_config` line so it isn't regressed).
- `_consolidated_baseline.sql` — single self-contained end-state schema (squash of
  001→014). The user ran THIS in pgAdmin (not the migration chain) after a reset.
  The `_` prefix makes `run_migrations.py` ignore it.

**Schema changes:**
- New tables: `asset.step` (id, uuid, variant_id FK, type, audit, UNIQUE(variant_id,type)),
  `version.step` (like variant_version), `resource.step_resource` (step_version_id ↔ resource_id).
- `asset.asset_representation`: dropped `variant_id`, added `step_id` FK → asset.step.
- `asset.asset_variant`: dropped `type` and `sg_id`.
- Views (`asset_library`, `asset_publish_summary`) + functions (`delete_asset_cascade`,
  `validate_delete_asset_cascade`, `snapshot_variant_version_composition`,
  `refresh_variant_version_textures`) rerouted variant→representation through step.

**Reset used (kept user/project data):**
`DROP SCHEMA IF EXISTS asset, version, resource, type, library CASCADE;` then run the consolidated file.

**Phase 2 (server api/core) — DONE in code (needs image rebuild to run):**
- New: repos `asset_step_repo`/`step_version_repo`/`step_resource_repo`; routes `steps.py`/`step_versions.py`
  (registered in app factory); step junction added to `routes/resources.py` (flat `/step-version-resources`).
- Repointed: variant repo/route (dropped type/sg_id, removed `/variants/sg/<id>`); representation
  repo/route (variant_id→step_id, `/steps/<id>/representations`); `asset_full.py`/`asset_full_details.py`
  nest step; services `representation_service.py` + `publish_lod_version_service.py` resolve-or-create
  step (caller passes `step_type`). `variant_version_composition_repo` untouched (didn't break).

**Phase 3 (client_database) — DONE in code:**
- New: `models/step.py` (AssetStep/StepVersion), `step_client.py` (StepClient). Repointed
  representation/variant/resource/version/asset clients + models; `asset_tree.py` gained StepInfo;
  `asset_publish_summary_client` reads `step_type`. `publish_client.publish()`/`publish_textures()`
  now resolve-or-create the step (caller indicates `step_type`, falls back to representation_step/type)
  and publish a `version.step` track + `step_resource` (full). PublishResult has step_* fields.

**Still pending:** verification (rebuild API image — core_database is COPY'd not mounted —
`docker compose up -d --build assetdatabase`, then smoke endpoints); `client_database/examples/*`
scripts still pass old params (variant_type etc.) and need updating.

See [[steamroller-asset-database-architecture]] and [[runs-docker-db-himself]].
