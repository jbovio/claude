---
name: model-look-compatibility
description: "Compatibility = DIRECT version<->version link tables (model_look, look_texture); replaced the 002 group system via migration 003 on 2026-07-06; pending user migration run + rebuild"
metadata: 
  node_type: memory
  type: project
  originSessionId: 4a0d8c2d-a72e-4159-bc76-902feecc24fd
---

Compatibility system v2 (user pivoted 2026-07-06, replacing the 002 compatibility_group counter system): **direct link tables between concrete versions** — no groups, no derived rules.

- Tables (migration `003_compatibility_links.sql` + `004_compatibility_status.sql`): `version.model_version_look_version_compatibility` and `version.look_version_texture_version_compatibility`, each with `compatible BOOLEAN` (005 replaced the 004 status VARCHAR — user preferred bool storage; the API still exposes the 'compatible'/'incompatible'/'unknown' strings). TRI-STATE: row = declared verdict; no row = **unknown**. A breaking publish (compatible_with_previous=False) copies the previous version's links FORCED to 'incompatible' (publisher's declaration); True copies preserving status. Manual link endpoints/client UPSERT (can flip incompatible→compatible). model↔rig table deferred until the rig branch exists. RIG DESIGN AGREED 2026-07-07 (documented in api_database/docs/COMPATIBILITY.md section 7): on model publish, look and rig compatibility are SEPARATE parameters — global `compatible_with_previous` default + per-branch overrides `looks_compatible_with_previous` / `rigs_compatible_with_previous` (None = use global), because a UV change breaks looks but not rigs and vice versa.
- 003 also backfills pairs from the applied 002 groups + from composition links, then DROPS all 002 group columns (user had applied 002 to the live DB → append-only).
- DECLARED at publish (v3 semantics, user decision 2026-07-08): look publish REQUIRES `model_compatibility=[version numbers]` (built-with models; only omittable when the variant has no model versions); texture publish REQUIRES `look_compatibility=[version numbers]`. NO automatic seed-to-latest anymore — the lists are the only compatible links. `compatible_with_previous` is now OPT-IN tri-value on model/look publishes: None (default) inherits nothing (unknown), True inherits prev version's links w/ verdicts, False inherits them FORCED incompatible. Unknown version numbers in lists → 400. The Python client's lists also accept version OBJECTS (dataclasses / AssetSummary views / dicts, mixed with ints) — `_version_numbers()` in publish_client resolves `.version` for the wire and rejects wrong-branch objects (e.g. LookVersion in model_compatibility) with a TypeError.
- Manual: `POST/DELETE /asset-database/compatibility/{model-look,look-texture}` (accepts id lists + `status`, cross product, upsert) + client `CompatibilityClient.link_model_look([1,2,5], lv_id, status='compatible')`.
- Read: `GET /{model-versions,look-versions,texture-versions}/<id>/compatible-{looks,models,textures,looks}`; `/summary` annotates each look with `compatibility_with_model`. Client: `mv.compatible_looks()`, `look.compatible_models(version=None)`, `look.compatible_textures(version=None)`; `VersionView.is_compatible_with` was REMOVED (no local data to compare).
- generate_mockup_assets: fast rewrite (no AssetSummary — local Counters per variant, clean-DB assumption), spreads assets over LIBRARY_IDS [1-5] / PROJECT_IDS [1,4,5,6], scenarios all_compatible / non_breaking_update / breaking_change / look_before_model / manual_relink (upsert flow). New rockA steps: 008 breaking model, 009 look default with False (compatible w/ latest model, textures incompatible), 010 new textures (repair).

User reorganized client examples 2026-07-06: `examples/rock/` → `examples/test/` (example_asset_summary.py, compability_test.py); empty `examples/compability/` folder exists.

Pending (user runs himself, see [[runs-docker-db-himself]]): `python run_migrations.py` (005 pending; user confirmed 003+004 applied), container rebuild. Commits for the v2 refactor not yet requested.
