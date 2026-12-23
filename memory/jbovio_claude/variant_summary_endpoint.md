---
name: variant-summary-endpoint
description: New read-model GET /asset-database/summary/<asset>/<variant> returning the whole latest-version tree in one call
metadata: 
  node_type: memory
  type: project
  originSessionId: 7047f417-8065-4c62-b39f-f49b8687d307
---

Read-optimized aggregate endpoint that collapses the AssetSummary N+1 walk into ONE HTTP call: `GET /asset-database/summary/<asset_name>/<variant_name>` returns the LATEST version (number + status + resources) of every node under a variant — variant_version, model branch (model_version + representations), and the deep look branch (look → look_variant → look_representation → texture).

Implemented 2026-06-30 (server only):
- `core_database/repositories/summary/variant_summary_repo.py` — `VariantSummaryRepository`. Fixed small query budget (DISTINCT ON for latest-per-parent, `= ANY(%s)` for batched resource fetch per junction table); no per-node round trips. Sibling of `representation_tree_repo` (structure only) and `library_catalog_repo` (flat grid).
- `api_database/app/routes/variant_summary.py` + blueprint registered in `app/__init__.py`.
- Response keeps the real look_variant level (more faithful than nu.py's flattened shape). Verified live against rockA/default.

DONE 2026-06-30 (client side):
1. `SummaryClient` (client_database/.../tools/client/summary_client.py) + exported in __init__; `get_variant_summary(asset, variant)` returns the nested dict or None on 404.
2. `examples/asset_summary/verify_summary_vs_facade.py` — runnable PASS/FAIL check comparing endpoint vs the AssetSummary facade (oracle) in canonical form (repo has no pytest framework — examples-driven, like health_check.py).
3. `examples/nu.py` simplified to ONE SummaryClient call, same output shape (asset_variant_version / step_versions / model_repr_versions / looks_versions / look_repr_versions); `_versionInfo` now reshapes the endpoint dict instead of walking VersionViews.

4. DONE 2026-06-30: version-scoped mode via `?variant_version=N` — repo walks the carry-forward composition down the *_link tables (variant_version_model_version_link, model_version_representation_model_version_link, variant_version_look_version_link, look_version_variant_link, look_variant_representation_link, look_representation_texture_link). Same response shape as latest; `_assemble` shared, `group_*` params switch look nesting between entity-parent (latest) and link-parent-version-id (versioned). Route reads ?variant_version=N (404 if absent); SummaryClient.get_variant_summary gained variant_version kwarg.

All phases done. Latest mode verified live; user to confirm version-scoped (?variant_version=N) against the container (depends on composition *_link rows being populated by publish).

Related: this is the perf answer discussed alongside the (still un-built) opt-in `cache=`/`refresh()` on the [[prefers-assetsummary-facade]] facade — cache helps repeated access; this endpoint attacks first-access cost (what nu.py is dominated by). See [[step-layer-migration]] / [[look-texture-hierarchy]] for the tree shape.
