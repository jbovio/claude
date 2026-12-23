---
name: light-branch
description: "New LIGHT branch (light→light_variant, mirror of top 2 look levels) w/ carry-forward, model↔light compatibility, publish_light, facade lights; built 2026-07-16, user migration pending"
metadata: 
  node_type: memory
  type: project
  originSessionId: e14b2cfa-ae56-436e-8b20-30c02c7835dd
---

New **LIGHT branch** under asset.variant (4th branch: model/rig/look/light), mirror of the TOP TWO look levels — no representations/textures below. Implemented 2026-07-16.

Structure: `representation.light` (UNIQUE(variant_id,name), 1:1 with variant in practice — named after the variant, like look) → `version.light_version` → `representation.light_variant` (day/night/default) → `version.light_variant_version`, plus `resource.light_version_resource` / `resource.light_variant_resource`.

Composition (carry-forward, same as look): `version.light_version_variant_link` (light_version→light_variant_versions) and `version.variant_version_light_version_link` (variant_version pins lights). `publish_light` bumps the variant_version; all other publishes carry lights forward (`_write_composition` gained published_light_id/new_light_version_id and returns `light_version_ids`).

Compatibility: **model↔light** (`version.model_version_light_version_compatibility`, tri-state like model↔look). `publish_light` REQUIRES `model_compatibility=[...]` when the variant has model versions; `compatible_with_previous` opt-in inheritance. Manual endpoints `/asset-database/compatibility/model-light`. NO look↔light compat; lights NOT in assemblies (deliberate, per user).

Server: migration `003_light_branch.sql` (also folded into 001_baseline; delete_asset_cascade + validate extended), 9 repos, routes lights/light_versions/light_variants/light_variant_versions, publish/light (+validate), variant_versions composition + model-versions compatible-lights endpoints, variant_summary_repo `lights` key, representation_tree lights, library ledger branches light/light_variant (now 12 version tables), reset_test_data (sql + service) truncate lists.

Client: models/light.py, LightClient, LightVariantClient, resource/compat/publish clients extended, AssetSummary facade: `variant.lights` / `variant.light(name)` → LightSummary (versions, light_variants(), composition(), compatible_models()), `ModelVersionView.compatible_lights()`, `VariantVersionView.composition()['light_versions']`, `asset.next_light_versions()`, `_BRANCHES` has "light". Examples: `examples/lights/001_publish_light.py`, `examples/asset_summary/get_light.py`.

**Pending**: user runs migration 003 in pgAdmin + Docker rebuild — CONFIRMED still pending 2026-07-16: running API container returns 404 on POST /asset-database/publish/light (route exists in source, container predates it). `replicate_cube_publishes/run_all.py` steps 001-012 all PASS against it; 013_publish_light fails on that 404 until rebuild. Also fixed that day: 011_publish_look_red_v002.py was a byte-copy of 009 with LOOK_VARIANT="default" — now publishes "red". [[variant_summary_endpoint]] consumers and `verify_summary_vs_facade.py` not yet asserting lights.

Related: [[look_texture_hierarchy]], [[model_look_compatibility]], [[rig_branch]], [[migrations_consolidated_2026-07-10]]
