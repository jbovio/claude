---
name: reference_data_seed
description: seed_reference_data.sql captures the user/project/asset_type/library reference rows that DB recreate wipes
metadata: 
  node_type: memory
  type: project
  originSessionId: d8f79815-36e6-413e-a610-20fb171a664b
---

The reference data that `reset_test_data.sql` *keeps* (user, project, type.asset_type, library) was never captured as a seed file — it was hand-inserted into the old DB. A fresh DB (DROP SCHEMA + `001_baseline.sql`) brings those tables up empty, which breaks the replicate_rock_publishes examples (they hard-code USER_ID=4, PROJECT_ID=1, ASSET_TYPE_ID=1, LIBRARY='steamroller').

Created `core_database/seed_reference_data.sql` (next to reset_test_data.sql) to capture it. Idempotent (`ON CONFLICT DO NOTHING` + sequence setval). Run after recreate:
`psql -U steamroller -d asset_database -f core_database/seed_reference_data.sql`

On the 2026-06-30 recreate, only `asset_type` and `library` were actually empty (user/project had survived). library root_path seeded as `/assets`.

Related: [[version_project_link]], [[asset_library_tool]].
