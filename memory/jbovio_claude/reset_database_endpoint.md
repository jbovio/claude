---
name: reset-database-endpoint
description: POST /asset-database/admin/reset-test-data + client examples/RESET_DATABASE.py wipe all publish data keeping reference data
metadata: 
  node_type: memory
  type: project
  originSessionId: 3c479883-8e0a-4604-8155-076cd2c0cb45
---

Built 2026-07-06: HTTP twin of `core_database/reset_test_data.sql` so dev/test DB resets run from the client without psql.

- **Service**: `core_database/services/reset_test_data_service.py` (`ResetTestDataService.reset()`) — single `TRUNCATE ... RESTART IDENTITY CASCADE` over the same 30-table list as the .sql (keep both in sync); returns kept-counts (users/projects/libraries/asset_types) + assets_after.
- **Route**: `api_database/app/routes/admin.py` → `POST /asset-database/admin/reset-test-data`, guarded by body `{"confirm": "RESET"}` (else 400); `GET` on the same path is read-only and returns `{database, host, port}` (current_database()/inet_server_addr()) so clients show the target DB before confirming. Registered in `app/__init__.py`. No auth — dev/test only.
- **Client script**: `client_database/9.9.99_dev/examples/RESET_DATABASE.py` — needs `API_BASE_URL`; GETs and prints the target DB name before the interactive "type RESET" prompt, `--yes`/`-y` to skip; prints DB name again in the final report.
- The old `core_database/services/test_cleanup_service.py` is legacy (pre-refactor tables like `asset.asset_variant`, `version.lod_version`) — do not use/extend it.
- Reference data survives the reset but a full DB recreate still needs [[reference-data-seed]].
