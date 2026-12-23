---
name: Steamroller Asset Database Architecture
description: Three-repo structure for the steamroller asset database pipeline — api, client, and core packages
type: project
originSessionId: c6d0398f-3bb5-4f65-9ed5-99debbd44e2a
---
Sibling repos under `C:\steamroller_pipeline\packages\steamroller\` (note: the
folders are `api_database/`, `client_database/`, `core_database/` — distinct from
the older `steamroller_api_assetDatabase/` / `steamroller_tools_assetDatabase/`).

**As of 2026-06: the stack migrated Flask/Gunicorn/psycopg2 → Quart/Hypercorn/psycopg3
(async).** READMEs for `api_database/` and `client_database/` were rewritten on
2026-06-17 to document the current architecture.

**`api_database/`** — Quart REST API run by Hypercorn (4 workers), behind Nginx via Docker Compose.
- App factory in `database_GunicornDocker/api_database/app/__init__.py` (Quart, async); entrypoint `wsgi.py` → `hypercorn wsgi:app`.
- `core_database/` is now **bundled inside** `database_GunicornDocker/` (COPY'd into image at `/usr/src/core_database`, `PYTHONPATH=/usr/src`) — no longer mounted from a separate repo. Compose mounts only the `api_database/` app layer for live edits.
- URL prefix: `/asset-database/`. Health: `GET /asset-database/`.
- DB connection: async `psycopg_pool.AsyncConnectionPool` in `core_database/connection.py`, per-request via Quart `g` in `app/db.py`.
- New entities since the original schema: asset_types (`type` schema), libraries + asset_library view, asset_publish_summary view, model_versions & look_versions (per-variant tracks), texture_versions (per-LOD track), asset_projects M:N, variant_version composition.
- **Schema is migration-driven**: `core_database/migrations/NNN_*.sql` applied in order by `run_migrations.py`. `001_baseline.sql` = faithful squash of live schema; `002` = functions/views. Append-only, idempotent. `db_setup.py` retired as the DDL path (kept only as a connection helper).
- `test/` has Locust load tests.

**`client_database/`** — Rez client package v1.0.12, versioned under `9.9.99_dev/`. NO LONGER minimal/empty.
- `python/steamroller/tools/client/` has one `*_client.py` per entity + `http.py` (`ApiClient` base, `ApiError`/`NotFoundError`/`ConflictError`), `models/` dataclasses, and high-level `publish_client.py`.
- `PublishClient.publish()` orchestrates asset→variant→representation→LOD→resources in one call (resolve-or-create, independent model/look/texture version tracks, `dry_run`/`validate`, `publish_textures`). Returns `PublishResult`.
- `package.py` sets `API_BASE_URL` (default `http://localhost`); `from_env()` reads it. Requires general_utils, shotgun_api3, sgtk, requests, python.
- `examples/` has runnable scripts (health_check.py, oliviaShirt/oliviaHightops publish flows, assembly, asset_library, delete_asset). `SETUP_STEPS.md` = setup guide.

**`core_database/`** (standalone copy) — Core Python library, versioned under `9.9.99_dev/`.
- `python/steamroller/tools/assetDatabase/`
  - `base.py` — `BaseRepository` with generic CRUD (fetch_one, fetch_all, create, update, delete, list_all, get_by_id, get_by_uuid)
  - `connection.py` — `get_connection()` / `get_pool()` reading from `.env` (DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD)
  - `db_setup.py` — DDL: creates schemas (user, project, asset, version, resource), tables, and `set_updated_at` triggers
  - `repositories/` — per-entity repos inheriting BaseRepository: asset, project, resource, user, version sub-dirs
  - `services/` — multi-repo services: `lod_service.py`, `representation_service.py`, `test_cleanup_service.py`
  - `models/` — dataclass-style models: asset, project, resource, user, version
  - `examples/` — standalone runnable scripts showing usage patterns

**`client_database/`** — Rez client package (`steamroller.client.database` v1.0.12). Adds `bin/` and `python/` to env when rezed. Currently minimal — `python/steamroller/tools/client/` directory is empty.

**Database schema hierarchy:**
```
asset.asset
  └─ asset.asset_variant  (type, sg_id)
       └─ asset.asset_representation  (name, type, sg_id)
            └─ asset.asset_lod  (name)
                 └─ version.lod_version
version.asset_version   ─ linked to asset
version.variant_version ─ linked to variant
version.representation_version ─ linked to representation
resource.resource ─ linked to any version level via junction tables
asset.asset_project ─ M2M asset ↔ project
```

All tables have: id (SERIAL PK), uuid, created_at, updated_at, created_by, modified_by (audit columns). ShotGrid IDs (sg_id) are unique nullable ints for pipeline integration.

**Why:** The api_database docker-compose mounts core library at runtime, so core_database changes are reflected without rebuilding the image.
