---
name: steamroller-local-db-test-harness
description: How to verify api_database / client_database changes end to end on this machine without touching the real database
metadata:
  node_type: memory
  type: reference
  originSessionId: 3584d697-a2ea-4171-8dd3-50e17042497e
  modified: 2026-10-05T17:21:19.555Z
---

The asset-database stack can be tested locally with no access to the real DB:

- **Postgres:** PostgreSQL 18 binaries are installed at `C:\Program Files\PostgreSQL\18\bin`. `initdb` a throwaway cluster in the session scratchpad and start it with `pg_ctl` on a spare port (54329 was used). Port 5432 is the user's own server: leave it alone. `pg_ctl start` keeps the calling shell attached, so expect that command to time out into the background.
- **Schema:** apply `core_database/migrations/0*.sql` in order with `psql -v ON_ERROR_STOP=1`, then `core_database/seed_reference_data.sql` (user 4, project 1, asset type 1, library `steamroller`).
- **API:** Python 3.12 is `C:\Libraries\python\Python312\python.exe` (`py -3`; bare `python` is the Store stub) with quart, hypercorn, psycopg installed. On Windows psycopg async needs a selector loop: launch with `asyncio.run(serve(app, cfg), loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()))` and set `DB_HOST/DB_PORT/DB_NAME/DB_USER/DB_PASSWORD` in `os.environ` before importing the app (the repo `.env` points at the real server; `load_dotenv` does not override existing env vars).
- **End to end:** `database_examples/.../replicate_cube_publishes/run_all.py` with `API_BASE_URL=http://127.0.0.1:<port> USER_ID=4 PROJECT_ID=1 LIBRARY=steamroller ASSET_NAME=cube ASSET_TYPE_ID=1`.
- **Restarting the API:** Windows lets several processes listen on the same port, and the OLDEST one keeps answering. Before starting a new API kill EVERY pid that `netstat -ano` lists as LISTENING on the port, not just the first; otherwise tests silently hit the previous database. In Git Bash, `taskkill //PID` breaks when `MSYS_NO_PATHCONV` is set (use `env -u MSYS_NO_PATHCONV taskkill ...`), and arguments like `/assets` get rewritten to `C:/Program Files/Git/assets` when it is not set.
- **Library root:** the seed library `steamroller` has `root_path = /assets`; `publish_shading` requires every path to start with the library root.
- **Unit tests:** `python test/test_publish_payloads.py` from the `api_database` root (unittest, run by path; pytest is not installed).

Related: [[user-runs-db-migrations-manually]].

- **Since 2026-12 the cube / singleAssembly examples need (local DB only):** library named `pipeline` (root `/pipeline`; singleAssembly items hardcode it), project named `pipelineTest`, and the pair in `library.library_project`. Set these BEFORE starting the API (the pair is cached; a late insert keeps answering 403 until a restart), then run with `LIBRARY=pipeline USER_ID=4 PROJECT_ID=1`.
