# Environments

Which databases and APIs exist, how to tell them apart, and how a change moves
from a workstation to production.

## Open questions

- (Decided 2026-11-10: production goes straight to `enforce` on its next
  deploy; preconditions in [DEPLOY_KOMODO.md](DEPLOY_KOMODO.md) "Production
  is NOT running what its Environment says".)
- The current list of admins (global role) per environment:
  `SELECT u.email, r.role FROM "user".user_global_role r JOIN "user"."user" u ON u.id = r.user_id;`
- Is there a maintenance window for production?
- What is the database `asset_Db` on the same server? It has none of the
  schema (every row of `migration_status.sql` is MISSING, 2026-11-06) and no
  Stack points at it. Probably an old or empty database; confirm and drop it,
  or document what it is for, so nobody mistakes it for production again.

## The three environments

| | Local | DEV sandbox | Production |
|---|---|---|---|
| API | `http://localhost:81` (Docker Compose, `NGINX_PORT` defaults to 81) | `http://10.100.0.43:82` | `http://10.100.0.43:81` |
| Komodo Stack | — | `dev_api_database`, the branch under development | `api_database`, branch `main` always (repo `steamroller-animation-pipeline/api_database`) |
| Database | throwaway PostgreSQL 18 cluster on a spare port, or the sandbox | `asset_sandbox` on `10.100.0.43:5432` | `asset_database` on `10.100.0.43:5432` |
| DB user | local | `steamroller` | `steamroller` |
| Containers | your machine | Komodo on `10.100.0.43` | Komodo on `10.100.0.43` |
| Storage | `D:/Nextcloud/Pipeline:/pipeline:ro` or none | `/mnt/nc2-*` shares, mounted by IT | `/mnt/nc2-*` shares, mounted by IT |
| Libraries (2026-11-06) | seed | `loadtest`, `olivia`, `pipeline`, `steamroller`, `test_library_1..4` | `steamroller` only |
| Who writes | you | pipeline team, test scripts, `database_examples` | the pipeline tools only |
| `AUTH_MODE` | off | `enforce`, running (`401 missing bearer token` without token) | `enforce` configured, **not running**: serves without token (old deploy) |
| `AUTHZ_MODE` / `AUTHZ_LIBRARY_MODE` | off | `enforce` / `enforce` | `enforce` / `enforce` configured; no effect until PIPELINE-2277 is on `main` |
| `AUTHZ_SHARED_PROJECT` | unset | `SHARE` configured and the project exists (id 44, created 2026-11-10, linked to library `steamroller`; no assets linked; no member rows, so only global admins can publish there until someone is given `publisher` in it). Migration `009` expects the name `public`: apply `009`, `_support_009/rename_share_to_public.sql`, then `AUTHZ_SHARED_PROJECT=public` and Deploy, in one sitting. Whether this was done is **not checked** (2026-12-10, see [MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md) "009 and the shared project name") | `SHARE` configured; project not created yet. Create it as `public` from the start (`_support_005/create_share_project.sql -v name=public`) and set `AUTHZ_SHARED_PROJECT=public` before the PIPELINE-2277 Deploy; the permission migrations are not applied yet |
| `MEDIA_AUTH` (signed `/media` URLs) | off | `enforce`, active (unsigned `/media` -> `401`, checked 2026-11-11) | `enforce` configured; not active until the PIPELINE-2277 deploy |
| Periodic ShotGrid sync (`COMPOSE_PROFILES=sgsync`) | off | **on, running** | configured; never ran (no `sgsync` service on `main` yet) |
| PostgreSQL | 18 | 16.15 (same server as production) | 16.15 |
| Post-baseline migrations `002`-`010` (`007` tags / version status, `008` drop `belongs_project_id`, `009` `is_public`, `010` publish log; next is `011`) | all | `002`-`006` applied (checked read-only 2026-11-10), `007`-`008` applied (checked 2026-11-11); `009` **not checked**; `010` reported applied and backfilled ([PUBLISH_LOG_GUIDE.md](PUBLISH_LOG_GUIDE.md)), not re-checked | `002`-`004` not checked, `005`-`010` not applied; `022`-`027` missing |
| ShotGrid data | seed | 38 projects, 144 users, 489 `shotgrid` memberships | 1 project, 3 users: never synced |
| Deploy | — | manual, in Komodo, Run Build on | manual, in Komodo, Run Build on |
| Komodo access | — | IT and Pipeline | IT and Pipeline |

Facts from the health check on 2026-11-06: both Stacks are on the database
their Environment names (`matches_env: true`); PostgreSQL answers from
`172.20.0.2`, a Docker bridge address, so the database server is itself a
container on `10.100.0.43`; production had **no assets or published versions
yet** (`/assets` empty, `resources.sampled: 0`), one library (`steamroller`,
`root_path` `/assets`) and one project. The same server holds a third
database, `asset_Db`, with no schema (see open questions).

**Schema drift (2026-11-06)**: `asset_sandbox` has the full `001`-`027` chain;
`asset_database` stops at `021`, so production is missing the ShotGrid id
columns the code on `main` uses, so the code is ahead of the production
schema. Catch-up procedure and consequences:
[MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md) "Production is behind".
Until it is done, do not publish to production.

Tell them apart from the outside: `GET /asset-database/health/volumes`, key
`database.connected.name`, says which database the API is really on. Run
`migration_status.sql` and every maintenance query **connected to that name**,
never to whatever `psql` opens by default.

## How a client picks the environment

Every client call reads `API_BASE_URL`. Inside `rez env database_examples` the
value comes from `package.py` of **both** `client_database` and
`asset_library`; `asset_library` is applied later and wins, so the two must be
changed together or a sandbox/production switch silently does nothing. Outside
rez, the user-level Windows env var applies (`http://localhost:81` on the
pipeline workstation). Check with `echo $env:API_BASE_URL` at the rez prompt.

On 2026-12-15 both `package.py` files (`client_database` 9.9.99_dev,
`asset_library` 0.0.7, 0.0.8 and 9.9.99_dev) point at DEV
(`http://10.100.0.43:82`), with the production URL commented out next to it,
and `client_database` sets `API_AUTH_ENABLED=1` (`asset_library` requires
`client_database`, so it gets it too), so the rez tools send the SRA token.

## Promotion path of a change

```
workstation (local cluster + local API)
   -> git (api_database repo, its own; client_database / database_examples are separate repos)
   -> DEV sandbox: dev_api_database pointed at the feature branch, migration applied by hand
      on asset_sandbox, Deploy in Komodo, examples run against :82
   -> merge to main
   -> production: migrations on asset_database, Deploy of api_database (always main)
```

Rules:
- Schema first, then code, unless the code tolerates the old schema (see
  [MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md)).
- `core_database/` is COPY-ed into the image: a change there is not live until
  the image is rebuilt. With Komodo's Run Build on, every Deploy rebuilds, so
  any code change ships with a normal Deploy (a restart alone does not pull
  new code).
- Client and API move independently. The API runs Python 3.12 in Docker
  (`database_GunicornDocker/Dockerfile`). The client (`client_database`)
  requires an unpinned `python`, so it runs in the DCC's Python or whatever
  Python the rez context resolves; it is not tied to 3.7. The SRA login runs in
  its own `rez env lib_sra_auth python-3.13` process, and so does the
  on-demand download worker (`lib_asset_fetch`, `python-3.13`). A new route
  must exist on production before a client release that calls it reaches the
  artists.
- Nothing is written to sandbox or production from a script unless asked;
  `--dry-run` / `validate_*` first.

## Secrets

- On the Komodo host the variables live in each Stack's configuration
  (section **Environment**); Komodo generates the `.env` next to the compose
  file from it at every deploy, so that file is never edited by hand. Secrets
  are Komodo variables referenced as `[[NAME]]` (the database password is
  one). Only people with Komodo access can read them. The local `.env` in
  `api_database/` is for a workstation only. None of them is ever committed,
  pasted or quoted.
- `AUTH_MODE`, `AUTHZ_MODE`, `AUTHZ_LIBRARY_MODE` live in the same `.env`; a
  typo stops the API at startup (deliberately). The PostgreSQL session
  timeouts `DB_LOCK_TIMEOUT` / `DB_STATEMENT_TIMEOUT` /
  `DB_IDLE_IN_TRANSACTION_TIMEOUT` (defaults `60s` / `120s` / `120s`,
  `core_database/connection.py`) also live there; a value that is not a plain
  duration (`500ms`, `30s`, `2min`, `0` = off) raises an error on connect.
- Credentials are **not rotated** (2026-11-10). The order to follow when one
  must change is in [DEPLOY_KOMODO.md](DEPLOY_KOMODO.md) "Credentials"; both
  Stacks share the PostgreSQL user `steamroller`, so a password change touches
  both at once.

## Exposure

Ports 81 and 82 on `10.100.0.43` are reachable from the studio network; nginx
is the only entry point (the API container exposes 8000 to the compose network
only), and only through the studio VPN. `library/assets` is public for
`AUTH_MODE` but filtered (`403` anonymous) by `AUTHZ_MODE=enforce`.
`media/*` is public until `MEDIA_AUTH=enforce` (signed URLs, see
[PERMISSIONS.md](PERMISSIONS.md) "Media: signed URLs"): with private projects
in the studio, a VPN user could otherwise read their thumbnails and GLBs by id.
DEV is protected since 2026-11-11; production stays open until its
PIPELINE-2277 deploy.
