---
name: published-library-tracking
description: published_library_id NOT NULL snapshot on all 10 version tables (migration 008) + publication ledger endpoint; publish now requires the asset/assembly to have a library
metadata: 
  node_type: memory
  type: project
  originSessionId: 550da4d1-4d1a-4969-9f1c-8c29455525cc
---

Library tracking per version (built 2026-07-08), mirror of [[version-project-link]]:

- **Migration 008_published_library.sql**: `published_library_id INTEGER NOT NULL REFERENCES library.library(id)` on the 10 version tables (variant/model/representation_model/look/look_variant/look_representation/texture/rig + assembly_variant/assembly_look). Backfill from root entity's library, pre-check aborts if entities with versions lack a library, indexes `idx_*_library`, and BEFORE INSERT guards: the stamped library must EQUAL the root entity's current library (honest snapshot; later entity moves don't rewrite history).
- **publish_service**: `_require_library()` helper; `_resolve_asset` now enforces library like `_resolve_assembly` (new asset needs `library_id`, existing without one rejects the publish). All 16 version-create sites stamp `published_library_id` from the root entity. `_attach_textures` and `_publish_assembly_look_version` take a `library_id` param.
- **Ledger endpoint**: `GET /asset-database/libraries/<id>/published-versions` (?project_id=&branch=&limit=&offset=) — UNION ALL across the 10 tables in `LibraryRepository.get_published_versions()`; branches: variant|model|model_representation|look|look_variant|look_representation|texture|rig|assembly_release|assembly_look.
- **Read side**: variant_summary `_version_obj` now includes published_project_id/published_library_id; library_catalog versions include published_library/published_project names.
- **Client**: version dataclasses + `VersionView`/assembly views expose `published_project_id`/`published_library_id`; `LibraryClient.get_published_versions()`; example `examples/asset_summary/get_published_library.py`. Raw `create_model_version`/`create_look_version` and the 7 raw POST version routes now require both fields (5 of those routes were already broken pre-change — missing published_project_id).

**Behavior change**: any publish (model/look/looks/models/rig/textures/assembly) FAILS with a clear ValueError if the asset/assembly has no library. User migration (`python run_migrations.py`) + Docker rebuild pending as of 2026-07-08.
