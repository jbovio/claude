---
name: variant-version-composition
description: variant_version carry-forward composition — links model_version + look_version per release
metadata: 
  node_type: memory
  type: project
  originSessionId: dd13f938-c128-44c7-8924-35b07783e82d
---

Feature added 2026-06-23: each `version.variant_version` is a **carry-forward
snapshot** of its branch versions (decision: pin only branch roots —
`model_version` + `look_version`, NOT representation/lod/texture).

**Schema** (two M:N junctions, `ON DELETE CASCADE` both FKs):
`version.variant_version_model_version` (UNIQUE variant_version_id — one model
per release) and `version.variant_version_look_version` (one row per named look).
SQL in `api_database/database_GunicornDocker/core_database/migrations/002_variant_version_composition.sql`
(append-only, user runs in pgAdmin) and mirrored into `001_baseline.sql`.

**Carry-forward** lives in `publish_services/publish_service.py` `_write_composition()`:
`_publish_asset_variant` now returns `prev_vv` (the prior latest). On publish_model/
publish_models → pin the new model_version, carry forward all looks from prev_vv.
On publish_look → override the published look's version, carry forward the model +
other looks. Net: publish a new look (model untouched) → new variant_version pins
new look_version + carried model_version.

**Repos:** `repositories/version/variant_version_{model,look}_version_repo.py`
(get_model_version / get_look_versions return full version rows; look rows carry
`look_id`). **Route:** `GET /asset-database/variant-versions/{id}/composition`.
**Client:** `VariantClient.get_variant_version_composition()`; `AssetSummary`
`VariantVersionView.composition()` → `{model_version: VersionView|None,
look_versions: [VersionView]}`. Note `vv.representations()` stays VARIANT-level;
`.composition()` is the per-release snapshot.

**Apply:** run migration 002 in pgAdmin, then rebuild image (core_database is
COPY'd, not mounted): `docker compose up -d --build assetdatabase`. Historical
variant_versions have NO composition rows until re-published (carry-forward builds
forward). See [[prefers-assetsummary-facade]] and [[runs-docker-db-himself]].
