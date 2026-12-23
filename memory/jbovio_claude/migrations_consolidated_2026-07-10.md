---
name: migrations-consolidated-2026-07-10
description: Second baseline consolidation — 001-008 squashed into 001_baseline.sql on 2026-07-10; old files archived; rig added to delete_asset_cascade
metadata: 
  node_type: memory
  type: project
  originSessionId: 01746412-bec0-450c-8966-77f32e7ada2e
---

On 2026-07-10 the migration chain 001–008 in api_database
(`database_GunicornDocker/core_database/migrations/`) was squashed into a
single `001_baseline.sql` (~2000 lines, sections 1–17). The incremental files
(compatibility 002–005, assembly 006, rig 007, published_library 008) were
moved to `_archive_pre_consolidation_2026-07-10/` (old baseline kept as
`001_baseline.ORIGINAL.sql`). Migration numbers referenced in older memories
([[model-look-compatibility]], [[assembly-system]], [[rig-branch]],
[[published-library-tracking]]) now refer to those archived files; the next
new migration starts at `002_`.

Baked into the new baseline: direct compatibility links with `compatible`
BOOLEAN (002-005 net effect, no group machinery), assemblies, rig branch,
`published_library_id` NOT NULL on all 10 version tables, project guards
(section 14), library guards (section 15), assembly consistency guards
(section 16).

**Deliberate behavior change:** `asset.delete_asset_cascade` /
`validate_delete_asset_cascade` now delete the rig branch too — migration 007
had forgotten to extend them, so an asset with a rig could not be
cascade-deleted on the old chain. Deleting an asset that is an assembly member
still fails on the `assembly_look_item` FKs (intentional protection).

The reset DROP now must include the assembly schema:
`DROP SCHEMA IF EXISTS asset, version, resource, type, library, representation, assembly CASCADE;`
