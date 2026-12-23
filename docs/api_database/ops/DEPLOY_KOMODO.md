# Deploy and restart (Komodo)

How the containers get to the DEV sandbox and production hosts, how to restart
them, rebuild them, and roll back.

## The two Stacks (Komodo on `10.100.0.43`, confirmed 2026-11-06)

| Komodo Stack | Port | Database (`DB_NAME`) | Source |
|---|---|---|---|
| `api_database` | 81 (production) | `asset_database` | repo `steamroller-animation-pipeline/api_database`, branch **`main`, always** |
| `dev_api_database` | 82 (DEV sandbox) | `asset_sandbox` | same repo, **the branch under development** (changes with the work; on 2026-11-10 a branch containing `feature/PIPELINE-2277-permissions`, the only code with the `sgsync` service and `/me`) |

Branch policy: `api_database` only ever runs `main`. To test a feature, point
`dev_api_database` at its branch in Komodo (Config -> Git), deploy, test;
merge to `main`; deploy `api_database`; then point DEV back at `main` or at
the next feature branch. Before a production deploy, check that the
migrations the merged code needs are on `asset_database`
([MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md)).

Access to Komodo: the **IT** and **Pipeline** departments.

- Both Stacks deploy **from the git repo**, so the `docker-compose.yml`,
  the Dockerfiles and the nginx config that run are the committed ones. There
  is no second copy of the volume lines to keep in sync.
- The variables (`DB_*`, `AUTH_MODE`, `SG_*`, ...) are edited in the Stack's
  configuration, section **Environment**. At every deploy Komodo writes that
  text to the file named in **Env File Path** (`.env`, relative to the Run
  Directory, i.e. next to `docker-compose.yml`), which is the file the compose
  services read through `env_file: .env`. So there is a `.env` on the host,
  but it is **generated**: a hand edit is overwritten by the next deploy.
  Changing a value means editing the Environment and redeploying.
- Secrets are not typed there: `[[NAME]]` is replaced at deploy time with the
  Komodo Variable / Secret of that name. `DB_PASSWORD` is
  `[[API_DATABASE_DB_PASSWORD]]`.
- The health check confirms both Stacks are on the database their environment
  names (`database.matches_env: true` on 81 and 82, 2026-11-06). PostgreSQL
  answers from `172.20.0.2`, a Docker bridge address: the database server is a
  container on the same host, reached through the host IP `10.100.0.43:5432`.

### Environment of both Stacks (read in Komodo, 2026-11-10)

The two Environments are identical except for the two lines that select the
port and the database:

| Variable | `dev_api_database` | `api_database` | Effect |
|---|---|---|---|
| `DB_HOST` / `DB_PORT` | `10.100.0.43` / `5432` | same | the PostgreSQL server |
| `NGINX_PORT` | `82` | `81` | the port of the Stack (`${NGINX_PORT:-81}` in the compose file) |
| `DB_NAME` | `asset_sandbox` | `asset_database` | **the one line that must never be copied between Stacks** |
| `DB_USER` | `steamroller` | same | |
| `DB_PASSWORD` | `[[API_DATABASE_DB_PASSWORD]]` | same Komodo variable | |
| `AUTH_MODE` | `enforce` | `enforce` | every non-public route needs a valid SRA token |
| `AUTHZ_MODE` | `enforce` | `enforce` | project roles are enforced |
| `AUTHZ_LIBRARY_MODE` | `enforce` | `enforce` | the library rule is enforced on publishes |
| `AUTHZ_SHARED_PROJECT` | `SHARE` | `SHARE` | every identified user is viewer of `SHARE`; a publish without `project_id` goes into it (`_support_005/create_share_project.sql` creates it). **Becomes `public` with migration 009** on both Stacks (009's `project.shared_project_name()` is fixed to `'public'`; with `SHARE` every `is_public` stays `false`). DEV: apply 009, then `_support_009/rename_share_to_public.sql`, then `AUTHZ_SHARED_PROJECT=public` and Deploy right away (until the container is recreated the API finds no shared project). A new environment (production): create it as `public` from the start, `_support_005/create_share_project.sql` with `-v name=public` (inside psql: `\set name public`). Details: [MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md) "009 and the shared project name" |
| `SG_SCRIPT_NAME` | `asset_db_project_sync` | same | the ShotGrid script user of the sync |
| `SG_SCRIPT_KEY` | set | set | **IT** moves it to a Komodo variable (`[[...]]`), like the database password |
| `COMPOSE_PROFILES` | `sgsync` | `sgsync` | enables the periodic ShotGrid sync service |

Not set, so at their defaults: `SRA_AUTH_URL`, `AUTH_CACHE_SECONDS`,
`AUTHZ_CACHE_SECONDS`, `SG_BASE_URL`, `SG_SYNC_INTERVAL` (600 s),
`SG_SYNC_ROLE` (`publisher`), `SG_SYNC_EMAIL_DOMAINS`,
`SG_SYNC_PROJECT_STATUSES`, `MEDIA_ROOTS` (`/assets,/usr/src/assetDatabase/dev_media`),
`MEDIA_URL_TTL_SECONDS` (3600), `DB_LOCK_TIMEOUT` (`60s`),
`DB_STATEMENT_TIMEOUT` (`120s`), `DB_IDLE_IN_TRANSACTION_TIMEOUT` (`120s`),
`SLOW_REQUEST_MS` (200). The three `DB_*_TIMEOUT` are the PostgreSQL session
timeouts of every API connection (`core_database/connection.py`): a publish
stuck on a lock, a runaway statement or a transaction left open is cancelled
and rolled back instead of holding its lock; keep them below the client's
write timeout (300 s). A value that is not a duration (`60s`, `500ms`,
`2min`, `0` = off) stops the API at startup. `SLOW_REQUEST_MS` logs slower
requests as a warning (`app/timing.py`, `0` disables). Meaning of each:
the variables table in the repo `README.md`.

### Signed `/media` URLs (`MEDIA_AUTH`)

Applied in Komodo on 2026-11-11 (reported by the pipeline team): two lines
in each Stack's Environment (`app/media_sign.py`; the model is in
[PERMISSIONS.md](PERMISSIONS.md) "Media: signed URLs"):

| Variable | `dev_api_database` | `api_database` | Effect |
|---|---|---|---|
| `MEDIA_SIGNING_KEY` | Komodo variable | Komodo variable | the HMAC key, at least 32 characters, **different per Stack** (DEV and production never share it). Generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `MEDIA_AUTH` | `enforce` | `enforce` | `/media` only with the catalog's signature or a token with `viewer` access |

State checked from outside on 2026-11-11:

| Stack | `/media/<id>` without signature or token | Bad signature | Reading |
|---|---|---|---|
| `dev_api_database` | `401 no signature and no verified token` | `403 bad signature` | **active** in `enforce` |
| `api_database` | served by the old deploy (some ids answer `500`, unrelated) | ignored | **not active yet**: the running code predates `MEDIA_AUTH`; it takes effect with the PIPELINE-2277 deploy |

- The exact names of the Komodo variables are IT's; this guide does not
  record them.
- Production goes straight to `enforce`, like the other modes: after its
  PIPELINE-2277 deploy run check 5 of "After every deploy, check".
- A change of these variables needs a Deploy (the container is recreated);
  a restart does not reread them.
- `MEDIA_AUTH` at `log` or `enforce` without a valid key stops the API at
  startup: `MEDIA_AUTH=... needs MEDIA_SIGNING_KEY of at least 32 ...`. Fix
  the Komodo variable (missing, too short, wrong name) and Deploy.
- Changing `MEDIA_SIGNING_KEY` invalidates every URL already handed out:
  open Asset Library sessions lose their thumbnails until reopened.
- Thumbnails and the 3D viewer empty right after switching to `enforce`: the
  Asset Library was opened before the deploy (close and reopen it), or the
  deployed branch does not have `app/media_sign.py`.

### Production is NOT running what its Environment says (found 2026-11-10)

The Environment only reaches the containers **at deploy time**. Checked from
outside on 2026-11-10, production answers like an older deploy:

| Probe | With this Environment and `main` deployed | What port 81 answered |
|---|---|---|
| `GET /asset-database/projects` without token | `401` (`auth.py` is on `main` since 2026-10-29, `AUTH_MODE=enforce`) | `200`, data served |
| `GET /asset-database/me` | not on `main` yet (PIPELINE-2277) | `404` |
| Data written by the ShotGrid sync | none: the `sgsync` service and the sync code exist only on `feature/PIPELINE-2277-permissions` | 1 project, 3 users, newest 2026-05-15 |

So the `api_database` containers were deployed before `AUTH_MODE=enforce`
(and probably before the current `main`) and have not been redeployed since.
**The next Deploy of `api_database` will apply everything at once.** With
`main` as of 2026-11-04 (`0bab819`) that means:

- `AUTH_MODE=enforce`: every caller without a valid SRA token gets `401`.
  The rez clients send one (`API_AUTH_ENABLED=1` in `client_database`), any
  other script or tool does not.
- The ShotGrid id columns (`023`-`027`) are used by that code and are
  **missing** on `asset_database`: routes and publishes that touch them fail
  with `500`. Apply the catch-up first
  ([MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md) "Production is behind").
- `AUTHZ_*`, `AUTHZ_SHARED_PROJECT` and `COMPOSE_PROFILES=sgsync` change
  nothing yet: `main` has no `authz.py` and no `sgsync` service. They take
  effect when PIPELINE-2277 is merged and deployed, and from then on they need
  `002`-`010` on `asset_database`, the memberships from the sync, the
  library pairs and the shared project `public`. With `enforce` and those missing,
  every publish is denied.

Order before pressing Deploy on `api_database`:

1. Catch up the schema: `022`-`027` now; `002`-`007`, `009` and `010` before
   the PIPELINE-2277 deploy; `008` right after it (see step 4). The branch
   that carries PIPELINE-2277 also carries the publish log (2286), tags
   (2301), assemblies (2305) and the version file routes (2324): they ship
   together, and none of them needs a migration beyond `002`-`010`. The
   `/files` routes (2324) need no migration but do need the rebuilt image:
   `app/routes/version_files.py` (hot-mounted) imports from `core_database`
   (baked into the image), so new app code on an old image stops the API at
   startup with an `ImportError`. Run Build is on, so a normal Deploy covers
   it; a restart does not.
2. **Decided 2026-11-10: production starts directly in `enforce`**, as
   configured, with no `log` period. So nothing is learned from `would deny`
   lines on production: every precondition below must be in place **before**
   the deploy that needs it, and checked on DEV first.
3. Deploy, then run "After every deploy, check" below, plus a read with a rez
   client (token) and one without token (must be `401`).
4. For the PIPELINE-2277 deploy, before pressing Deploy:
   - `002`-`007`, `009` and `010` applied on `asset_database` (check query
     in [MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md) "Checking what a
     database has"). `009` is harmless before the deploy (a column kept by
     triggers); `010` too (without it the API publishes and skips the log);
   - users and memberships loaded: one sync pass run from a workstation
     against `asset_database` (`python -m core_database.sync`, dry run
     first), because the `sgsync` service only starts with this same deploy
     and until its first pass every user has no project role;
   - library pairs in place (`seed_from_history.sql` reviewed and applied,
     `assign_project.sql` for the rest; production has one library,
     `steamroller`, and no published data, so it is the active projects into
     `steamroller`);
   - the shared project created **as `public`**
     (`_support_005/create_share_project.sql -v name=public`) and
     `AUTHZ_SHARED_PROJECT=public` in the Stack's Environment: 009's
     `project.shared_project_name()` is `'public'`, and with `SHARE` every
     `is_public` stays `false`;
   - at least one admin granted (`_support_003/grant_role.sql`);
   - the `supervisor` rows given by hand to the people who curate
     (`assetdb_manager project add --role supervisor`): the sync only gives
     `publisher`.
   Right after the deploy: apply `008_drop_belongs_project_id.sql` (read-only
   preview: `_support_008/precheck.sql`). **Never before the deploy**: the
   code before PIPELINE-2277 still reads `belongs_project_id`, and once the
   column is gone every asset and assembly query fails. Then check a publish
   with a real user and `/me` for that user.

Images: each service has its own locally built image named
`<stack>-<service>` (`dev_api_database-assetdatabase`,
`dev_api_database-nginx`, `dev_api_database-sgsync`), all on the network
`dev_api_database_default`. `assetdatabase` and `sgsync` are built from the
same Dockerfile but are **separate images**: a build of one does not refresh
the other, so after a `core_database/` change rebuild both (a Stack-wide
build does).

### How a deploy happens

**Deploys are manual** (confirmed 2026-11-10). Nothing is deployed by a push:
someone opens Komodo, picks the Stack (`dev_api_database` or `api_database`)
and presses **Deploy** / **Redeploy**. Consequences:

- A merge to the Stack's branch changes nothing until someone deploys. The
  two Stacks are deployed separately, so DEV can run a newer commit than
  production even when both follow the same branch: deploy DEV, test, then
  deploy production.
- The record of who deployed what and when is the Stack's **Updates** list in
  Komodo. Check it before a migration to know which commit each Stack runs.

- **Run Build is on** (confirmed 2026-11-10): every deploy runs `docker
  compose build` first, so a change in `core_database/` ships with a normal
  Deploy, and both `assetdatabase` and `sgsync` images are rebuilt.

From the host, the running image's build time tells whether the last
`core_database/` change is in:

```bash
docker image inspect --format '{{.Created}}' $(docker compose images -q assetdatabase)
```

### Is the ShotGrid sync (`sgsync`) running?

`sgsync` is a compose service behind the profile `sgsync`: a plain deploy does
**not** start it. It runs only if the Stack enables the profile. To check, in
this order:

1. **Stack page -> Services** (the list of the Stack's containers). Two
   services (`nginx`, `assetdatabase`) means the sync is off; a third one,
   `sgsync`, in state *running* means it is on.
2. **Config -> Environment**: a line `COMPOSE_PROFILES=sgsync` is the way to
   enable a profile from Komodo (Compose reads that variable). Also look at
   **Config -> Extra Args** for a `--profile` flag. Neither present = off.
3. **The `sgsync` service log** (click the service): one block per pass every
   `SG_SYNC_INTERVAL` seconds (default 600) with the counts of each step.
   Errors about `SG_SCRIPT_NAME` / `SG_SCRIPT_KEY` mean it runs but cannot
   read ShotGrid.
4. On the host, without Komodo: `docker ps --filter name=sgsync`.
5. From the data: new active ShotGrid projects and users appear in
   `project.project` / `"user"."user"` within one interval, and
   `project.project_user` gets `source='shotgrid'` rows.

To turn it on: add `COMPOSE_PROFILES=sgsync` plus `SG_SCRIPT_NAME`,
`SG_SCRIPT_KEY` (and optionally `SG_SYNC_INTERVAL`) to the Stack's
Environment, then deploy with build. The membership step needs migration
`002` in that database.

Before turning it on in **production** (`api_database`):

1. Check `002` on `asset_database` (the query in
   [MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md)). The project and user
   steps only use `project.project.sg_id` and `"user"."user".sg_id`, which
   production already has; without `002` the membership step ends `failed`
   and rolls back, every pass.
2. Dry run against production from a workstation, read-only, with `DB_*`
   pointing at `asset_database` and the `SG_*` set:
   `python -m core_database.sync --dry-run` from `database_GunicornDocker/`.
   It lists the projects, users and memberships it would create. Expect about
   the same volume as DEV (tens of projects, 140+ users, ~500 memberships).
3. The three lines (`SG_SCRIPT_NAME`, `SG_SCRIPT_KEY`,
   `COMPOSE_PROFILES=sgsync`) are already in the Environment of
   `api_database`; the sync starts with the first deploy of a `main` that
   contains PIPELINE-2277.
4. Check: the Services list shows `sgsync` running; its log shows a first pass
   with `ok` on the three steps; `/projects` on port 81 lists the new
   projects.

The admin route (`POST /admin/sync/shotgrid`, `admin_cli sync-shotgrid`)
is not an option on production yet: it needs a verified token (so
`AUTH_MODE` not `off`) whose user has the global role `admin` (migration
`003`, not checked there). The CLI dry run in step 2 is the way to preview.

What the data says (read-only checks, 2026-11-10):

| Stack | Evidence | Reading |
|---|---|---|
| `api_database` (production) | `COMPOSE_PROFILES=sgsync` and `SG_*` set; 1 project, 3 users, newest row 2026-05-15 | **never ran**: the deployed code has no `sgsync` service (see "Production is NOT running what its Environment says") |
| `dev_api_database` | `COMPOSE_PROFILES=sgsync` in the Environment; 38 projects and 144 users, all with `sg_id`; 489 `shotgrid` memberships created on 2026-11-05, -06 and -09 | **running**: the Services list showed `assetdatabase`, `nginx` (port 82) and `sgsync`, all RUNNING, on 2026-11-10 |

### Credentials

**Credentials are not rotated** (stated 2026-11-10): `DB_PASSWORD` and
`SG_SCRIPT_KEY` keep the value they were created with. That is the current
practice, not a procedure. When one has to change anyway (a leak, someone with
Komodo access leaves), the order is:

- `DB_PASSWORD`: both Stacks connect as the same PostgreSQL user
  (`steamroller`), so one change touches both. `ALTER ROLE steamroller
  PASSWORD '...'` on the server, then update the Komodo variable
  `API_DATABASE_DB_PASSWORD` (once: both Stacks reference it) and redeploy
  **both** Stacks, since the
  value only reaches the containers at deploy time; then the local `.env` of
  every workstation that uses it. Between the `ALTER ROLE` and the redeploy the running API keeps its
  open connections but cannot open new ones: do the three steps together.
- `SG_SCRIPT_KEY`: regenerate the key of the script user in ShotGrid, ask IT
  to update the Komodo variable that holds it, redeploy both Stacks.
- `MEDIA_SIGNING_KEY`: generate a new one, IT updates that
  Stack's Komodo variable, Deploy that Stack. Each Stack has its own key, so
  one change touches one Stack; the signed URLs already handed out stop
  working until the Asset Library is reopened.

Komodo variables are managed by **IT**. Never exercised; rehearse on
`dev_api_database` first.

### Decisions
- 2026-11-10: production runs `AUTH_MODE`, `AUTHZ_MODE` and
  `AUTHZ_LIBRARY_MODE` in `enforce` from its next deploy, without a `log`
  period.

No open questions left in this guide.

## What the stack is (from `docker-compose.yml`)

| Service | Image | Role | Restart |
|---|---|---|---|
| `nginx` | `nginxDocker/Dockerfile` (nginx 1.31.x) | entry point on `${NGINX_PORT:-81}:80`; proxies `/asset-database/` to the API with keep-alive and a re-resolving upstream, serves the root page | `unless-stopped` |
| `assetdatabase` | `database_GunicornDocker/Dockerfile` (python 3.12) | `hypercorn wsgi:app --bind 0.0.0.0:8000 --workers 4`; app layer hot-mounted, `core_database/` copied into the image; storage shares mounted `:ro` | `unless-stopped` |
| `sgsync` (profile `sgsync`) | same image | `python -m core_database.sync --interval ${SG_SYNC_INTERVAL:-600}`: ShotGrid projects, users, memberships | `unless-stopped` |

The nginx upstream re-resolves `assetdatabase` every 10 s, so restarting the
API container alone is safe: nginx picks up the new IP without a restart (the
history of that fix is in `nginxDocker/conf.d/default.conf`).

## Procedures (Komodo UI first; the compose commands are the equivalent on the host)

**Change an environment variable** (`AUTH_MODE`, `DB_*`, `SG_*`)
Stack -> Config -> Environment, edit, save, **Redeploy**. Then check
`health/volumes` (`database.matches_env`) and the API log for a startup error.

**Restart the API without redeploying** (hung worker)
Stack -> the `assetdatabase` service -> Restart; or on the host:
```bash
docker compose restart assetdatabase
curl -s -o /dev/null -w "%{http_code}\n" http://10.100.0.43:82/asset-database/health/volumes
```

**Deploy a code change in the app layer** (`database_GunicornDocker/api_database/`)
Push to the Stack's branch, then press Deploy on the Stack in Komodo (deploys
are manual). The folder is bind-mounted from the pulled repo, so no build is
needed.

**Deploy a change in `core_database/`, `requirements.txt` or the Dockerfile**
Push, then deploy **with build**. On the host the equivalent is:
```bash
docker compose up -d --build assetdatabase
docker compose --profile sgsync up -d --build sgsync     # if the sync is enabled
```
An old image after a `core_database/` change shows up as `501` on the admin
sync route, an unfiltered catalog with an error log, a `failed` step naming
a missing migration, or (from PIPELINE-2324 on) an API that does not start
with an `ImportError` from `app/routes/version_files.py`.

**Deploy with a migration**
Apply the migration first ([MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md)),
then the image.

**Roll back**
Images are built locally with fixed names (`<stack>-<service>`), so there is
no previous image to pick: roll back by pointing the Stack at the previous
commit (or reverting on the branch) and deploying, which rebuilds. Migrations are not rolled back with the code: the schema stays and the
old code must tolerate it (it does, by the append-only rule, unless a column was
dropped). If a migration must be undone, use its `_support_NNN/rollback.sql`.

**After every deploy, check**
1. `GET /asset-database/health/volumes` returns 200 and `database.matches_env` is `true`.
2. The API log has no startup error (an unknown `*_MODE` value stops it).
3. One read example from `database_examples` against the environment.
4. The `sgsync` container is running and its log shows a pass.
5. With `MEDIA_AUTH=enforce`: the Asset Library shows thumbnails and the 3D
   viewer, and `http://10.100.0.43:<port>/asset-database/media/1` opened in a
   browser without signature or token answers `401`.

## Logs

```bash
docker compose logs -f --tail 200 assetdatabase
docker compose logs -f --tail 200 nginx
docker compose logs -f --tail 200 sgsync
```
In Komodo: Stack -> Log, or click a service in the Services tab. Log
retention is not documented on purpose (decided 2026-11-10).
