---
name: pipeline-library-disk-and-db-access
description: "Where the `pipeline` library lives on disk, how to read the sandbox DB when the API is down, and the local USD/Maya tooling"
metadata:
  node_type: memory
  type: reference
  originSessionId: 512f20d6-769b-4488-89e9-cf8e71e9af08
  modified: 2026-10-28T18:28:45.713Z
---

- Library `pipeline` (id 6) has `root_path = /pipeline` (changed 2026-10-28 from `Nextcloud/pipeline`; the 476 resource paths were rewritten to `/pipeline/assets/<asset>/...`). On disk: `D:/Nextcloud/Pipeline` (capital P; Linux is case-sensitive). Windows clients map with `SRS_PATH_MAP=/pipeline=>D:/Nextcloud/Pipeline`.
- DOCKER-02 (dev API at http://10.100.0.43:82): `/mnt/nc2-steamroller` is the Nextcloud `steamroller` folder (Editorial_Testing/, publish/), mounted at `/steamroller` + `/assets`. As of 2026-10-28 the Pipeline folder was not exposed on DOCKER-02 (waiting on IT). Check mounts with `GET /asset-database/health/volumes?list=N`.
- `api_database/.env` points at DB `asset_sandbox` on 10.100.0.43:5432. On 2026-10-28 the HTTP API there did not answer, but a direct read-only psycopg connection with the `.env` creds worked (parse it with `dotenv_values`; the password breaks shell `source`). Set `conn.read_only = True`. Never write. See [[user-runs-db-migrations-manually]].
- Python 3.12 (`C:\Libraries\python\Python312\python.exe`) has `pxr`, so USDs can be validated there. Maya 2024/2025/2026 are installed; `mayapy` with `mayaUsdPlugin` + `fbxmaya` converts USD to .ma/.fbx.
- The cube sample files on disk predate the DB run of replicate_cube_publishes. On 2026-10-28 the missing files were generated, and all cube bindings were repointed from the legacy `materials/cubeMesh/...` to `materials/cube_texture_set/...` to match the DB. The legacy `cubeMesh/` and `materials/v001/` folders are still on disk, unreferenced.

Related: [[steamroller-local-db-test-harness]].
