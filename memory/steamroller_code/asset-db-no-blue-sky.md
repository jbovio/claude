---
name: asset-db-no-blue-sky
description: Asset database / asset library must not depend on or read from the Blue Sky DB; user-project permissions sync straight from ShotGrid
metadata:
  node_type: memory
  type: project
  originSessionId: 7a54b2d6-a9e8-42e8-bf91-6c72c88bf635
  modified: 2026-11-05T18:10:31.595Z
---

Decided 2026-11-05: the asset database and asset_library do NOT use Blue Sky (the separate
people/planning Postgres that `bluesky/` / `src/sync_module` syncs with ShotGrid + Productive).
User↔project permissions (`project.project_user`, source='shotgrid') come straight from ShotGrid
into the asset DB, plus manual grants; the API never queries ShotGrid at request time.

**Why:** user wants the asset DB independent — no ShotGrid dependency at runtime and no coupling to Blue Sky.
**How to apply:** don't propose reading SG_Employee/Blue Sky tables or adding asset-DB writes to the Blue Sky
sync_module; design the SG→project_user sync as its own job/endpoint in the asset-database stack.
Related: [[user-runs-db-migrations-manually]]
