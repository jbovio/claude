---
name: look-texture-hierarchy
description: Look branch deepened to 4 levels (look→look_variant→look_representation→texture) with carry-forward _link composition
metadata: 
  node_type: memory
  type: project
  originSessionId: ad6e5914-929e-4eec-b885-030ca633b3d3
---

The flat look branch (`look → texture_representation`) was redesigned into a
4-level hierarchy, mirroring the model-branch composition pattern:

```
representation.look                      (per variant; unchanged)
  version.look_version + resource.look_version_resource
  └─ representation.look_variant          (default / red / blue …)
       version.look_variant_version + resource.look_variant_resource
       └─ representation.look_representation (hero / proxy / card …)
            version.look_representation_version + resource.look_representation_resource
            └─ representation.texture       (replaces old texture_representation)
                 version.texture_version (FK texture_id) + resource.texture_resource
```

Composition via carry-forward `_link` bridges (schema `version`, written by
`publish_service`, NOT SQL — same as the model branch [[variant-version-composition]]):
`look_version_variant_link`, `look_variant_representation_link`,
`look_representation_texture_link`.

**SQL:** `migrations/004_look_texture_hierarchy.sql` — DROPs old
texture_representation/texture_version/texture_version_resource, adds the new
tables + indexes + triggers, rewrites `delete_asset_cascade` /
`validate_delete_asset_cascade` for the deeper branch. Incremental + idempotent.
Convention kept: `version`+`status` (not `number`); FKs `<parent>_id`.

**Server code (Fase 2) DONE 2026-06-24** (needs API image rebuild to run —
core_database is COPY'd not mounted: `docker compose up -d --build assetdatabase`):
- repos: representation `look_variant`/`look_representation`/`texture` (deleted
  `texture_representation_repo`); version `look_variant_version`/
  `look_representation_version` + 3 link repos; `texture_version_repo` repointed to
  `texture_id`; resource `look_variant_resource`/`look_representation_resource` +
  `texture_resource_repo` (deleted `texture_version_resource_repo`). All `__init__`
  exports updated (incl. top-level `repositories/__init__.py`).
- `publish_service.publish_look` / `validate_look` rewritten: full 4-level chain,
  generic `_write_link_composition` helper does bottom-up carry-forward at all 3
  link levels (defaults look_variant='default', representation='hero', texture optional).
- routes: `look_variants`, `look_variant_versions`, `look_representations`,
  `look_representation_versions`, `textures` (replaces `texture_representations`);
  `texture_versions` repointed to `/textures/<id>/versions`; `resources.py` junctions
  for look-variant/look-representation; composition GET endpoints on look/
  look_variant/look_representation versions; blueprints registered in app factory.

**client_database (Fase 3) DONE 2026-06-24:**
- models/look.py: added `LookVariant`/`LookVariantVersion`, `LookRepresentation`/
  `LookRepresentationVersion`, `Texture`/`TextureVersion` (FK `texture_id`); removed
  `TextureRepresentation`. models/__init__ + client/__init__ exports updated.
- clients: new `look_variant_client`, `look_representation_client`, `texture_client`
  (deleted `texture_representation_client`); `look_client.get_version_composition`;
  `resource_client` link/get for look-variant + look-representation junctions. Each
  version client has `get_version_composition` hitting the `_link` endpoints.
- `asset_summary`: LOOK branch rebuilt — `LookSummary.look_variants()` →
  `LookVariantSummary.representations()` → `LookRepresentationSummary.textures()` →
  `TextureSummary`; `.composition()` at each level returns Composed* wrappers
  (ComposedLookVariantVersion / ...RepresentationVersion / ...TextureVersion).
  `_BRANCHES` look reps_acc now walks look→look_variant→look_representation.
- `publish_client.publish_look` params updated to the 4-level chain (look_variant_name
  default 'default', representation_name default 'hero', texture_name optional + per-level
  resources). `rock/example_asset_summary.py` LOOK section updated. Other examples
  (oliviaShirt/oliviaHightops) left stale per user.

**Batch publish_looks added 2026-06-24** (analogous to publish_models): `publish_looks`
in publish_service + route `/asset-database/publish/looks` (+ `/validate`) + client
`PublishClient.publish_looks(representations, dry_run=, **shared)`. ONE call shares
variant_version/look_version/look_variant_version; each `representations` entry =
{representation_name, representation_type, representation_resources, textures:[{texture_name,
texture_type, texture_resources}]} → its own look_representation_version + textures, with
carry-forward at every link level. `examples/rock/publish_look.py` uses it (rockA: reps
material+binding+hero, texture under "hero"). NOTE: look branch has NO lods — each
look_representation just carries representation_resources (textures hang off the rep).

**Pending:** user applies migration 004 (DROP wipes existing texture data) + rebuilds
the API image, then verifies publish_look + asset_summary end-to-end. `db_setup.py`
(retired legacy DDL helper) still names old texture tables — stale, not on runtime path.
See [[step-layer-migration]] for the model-branch precedent.
