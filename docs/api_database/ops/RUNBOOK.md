# Runbook

Symptom -> what to check -> fix, for the failures seen or anticipated so far.
Start with the health check; it tells the database, the mounts and the sample
of files apart in one call.

```bash
curl -s http://10.100.0.43:82/asset-database/health/volumes | python -m json.tool   # sandbox
curl -s http://10.100.0.43:81/asset-database/health/volumes | python -m json.tool   # production
```

## Where the logs are

| What | Where |
|---|---|
| API (Hypercorn, app, `would deny` / auth warnings, startup volume report) | `docker compose logs assetdatabase` on the host / Komodo log view |
| nginx (502, upstream errors) | `docker compose logs nginx` |
| ShotGrid sync passes | `docker compose logs sgsync` |
| Per-request DB time | `Server-Timing` response header (`app/timing.py`, `core_database/instrumentation.py`); see `test/README.md` |
| PostgreSQL | the server's log on `10.100.0.43` (location to document in [ENVIRONMENTS.md](ENVIRONMENTS.md)) |

## Symptoms

### The API does not answer at all (connection refused / timeout)
1. Is nginx up? `docker compose ps`. If not: `docker compose up -d nginx`.
2. Is the port right? sandbox 82, production 81, local `NGINX_PORT` (81).
3. Host down or unreachable: that is a Komodo / infrastructure problem, not the API.

### `502 Bad Gateway` from nginx
- API container restarting in a loop: `docker compose logs assetdatabase`; a
  typo in a `*_MODE` variable or missing `DB_*` stops it at startup.
- Historic cause, fixed 2026-10-27: nginx cached a dead upstream IP after a
  container restart (`113: No route to host`), then port exhaustion under load
  (`99: Cannot assign requested address`). The current `upstream ... resolve`
  + keep-alive config in `nginxDocker/conf.d/default.conf` fixes both; if
  `502`s come back, check that this file is the one deployed and that the nginx
  image is >= 1.27.3.

### `503` on every route
- `AUTH_MODE=enforce` and the SRA auth server is unreachable from the container
  (deliberate: never `401` in that case). Check `SRA_AUTH_URL` and the host's
  network; set `AUTH_MODE=log` temporarily if the studio must keep publishing.
- Database unreachable: the log shows psycopg connection errors. Check the
  PostgreSQL server, `DB_HOST`/`DB_PORT`, `max_connections`.

### `health/volumes` returns 503
Read the report: [STORAGE_VOLUMES.md](STORAGE_VOLUMES.md) "Diagnosis" maps
every `note` to a fix. Most common: the Nextcloud share is not mounted on the
host after a reboot, so the API sees an empty folder (`is_mount: false`,
`entries: 0`).

### Thumbnails or GLB previews do not load in the asset library
Same as above, or the resource path is outside every allowed root. Check
`media_roots` and the library's `root_path` in the health report.

### `401` / `403` for one user or everybody
[PERMISSIONS.md](PERMISSIONS.md) "Quick diagnosis".

### A publish fails
- `400` with a message: validation (paths not under `library.root_path`, names
  with characters outside `a-z 0-9 _`, a declared compatibility version that
  does not exist). `validate_shading` runs the real publish and rolls it back,
  so it gives the same answer; the other `validate_*` only resolve what exists
  and can pass where the real publish fails ([PUBLISH_FLOW.md](PUBLISH_FLOW.md)
  "Dry runs").
- Start from the request id: the client's error message ends with
  `(request_id <id>)` (also in the API log line `publish <kind> rejected|failed`).
  `PublishLogClient.from_env().get("<id>")` or the Asset Library History shows
  the request and its error ([PUBLISH_LOG_GUIDE.md](PUBLISH_LOG_GUIDE.md)).
- `403`: permissions ([PERMISSIONS.md](PERMISSIONS.md)).
- Two publishes of the same entity at once no longer race: the publish takes a
  transaction-scoped advisory lock per entity (`PublishService._lock`,
  `publish_service.py`), so the second one waits for the first to commit and
  then gets the next version number. A publish that seems to hang is waiting
  on that lock; Postgres cancels it after `DB_LOCK_TIMEOUT` (60 s default,
  `core_database/connection.py`). A `500` with a unique violation on
  `(parent_id, version)` therefore means a write that bypassed the publish
  routes: report it. Note that the publish routes answer `500` for every
  unexpected error (`routes/publish.py`), not `409`.
- `500` naming a missing table or column: the image is newer than the schema
  (apply the migration) or the schema is newer than the image (rebuild). The
  publish was rolled back: one transaction per publish. Known case: production
  (`asset_database`) lacks `022`-`027` as of 2026-11-06, so any `sg_*` column
  is missing there ([MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md)
  "Production is behind").
- "asset has no library": by design, give the asset a library before
  publishing.

### A publish hangs, then fails
- **`500` "canceling statement due to lock timeout"**: the publish waited more
  than `DB_LOCK_TIMEOUT` (60 s) for a lock, usually another publish of the same
  entity that is itself slow or stuck. Nothing was written. Find the holder in
  `pg_stat_activity` (`wait_event_type = 'Lock'` for the waiter, the oldest
  `xact_start` of the same database for the holder), then retry.
- **`500` "canceling statement due to statement timeout"**: one SQL statement
  ran longer than `DB_STATEMENT_TIMEOUT` (120 s). Nothing was written. Report
  the request id: a slow query is a bug, not a setting to raise.
- **The transaction was ended by the server**
  (`idle_in_transaction_session_timeout`): a handler stopped mid-publish for
  more than `DB_IDLE_IN_TRANSACTION_TIMEOUT` (120 s); the publish was rolled
  back and its locks freed.
- **The client raised `ApiTimeoutError`** (no HTTP answer: 10 s to connect,
  300 s for a publish, `API_*_TIMEOUT` in `client_database`). Its message says
  whether the request was sent. Not sent: nothing reached the API, retry. Sent:
  the publish may have committed after the client gave up; look it up in the
  publish log (by user and time, `outcome=committed`) **before** publishing
  again, or it is published twice.
- The server timeouts are kept below the client's write timeout on purpose, so
  normally the API answers `500` before the client gives up.

### `503` from one feature, the rest works
A route whose table comes from a migration that is not applied on this
database answers `503` and the API logs it; publishes keep working.

| Route / feature | Needs |
|---|---|
| `/users/<id>/libraries`, library exceptions | `005_library_user.sql` |
| `PUT /libraries/<id>/visibility`, private libraries | `006_library_visibility.sql` |
| tags, `PUT .../variant-versions/<id>` with `status`, `/version-statuses` | `007_tags_and_version_status.sql` |
| `/publish-log`, Asset Library History | `010_publish_event_log.sql` |

Log line `publish log skipped: audit.publish_event is missing (apply migration
010)`: same cause; publishes are committed but not logged. Which migrations a
database has: [MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md) "Checking
what a database has".

### The API container stops at startup
- `ValueError: DB_LOCK_TIMEOUT='...' is not a duration` (or
  `DB_STATEMENT_TIMEOUT` / `DB_IDLE_IN_TRANSACTION_TIMEOUT`): the value must be
  a plain duration (`500ms`, `30s`, `2min`, `0`). Fix it in the Stack's
  Environment / `.env`.
- A typo in a `*_MODE` variable or a missing `DB_*` (see `502` above).

### The ShotGrid sync does nothing / deletes nothing
- `sgsync` container not running: it is an opt-in profile
  (`docker compose --profile sgsync up -d`; in Komodo, `COMPOSE_PROFILES=sgsync`
  in the Stack's Environment). How to check: [DEPLOY_KOMODO.md](DEPLOY_KOMODO.md)
  "Is the ShotGrid sync running?". Production had never been synced as of
  2026-11-10.
- `SG_SCRIPT_NAME` / `SG_SCRIPT_KEY` missing or wrong: `502` on the admin
  route, errors in the `sgsync` log.
- Mass-delete guard tripped (`aborted`): the pass would delete more than
  `SG_SYNC_MAX_DELETE_RATIO` of the `shotgrid` memberships. Usually ShotGrid
  answered a partial list. Investigate before `--force`.
- Another pass holds the advisory lock (`skipped`): wait.
- People outside `SG_SYNC_EMAIL_DOMAINS` are never created: use a manual row.

### Slow requests
- `Server-Timing` header shows where the time goes (`db`, `pool`, `app`), and
  `X-DB-Queries` how many queries a request made.
- The API log already lists them: `slow request <METHOD> <path> -> <status>:
  total=...ms db=...ms (<n> queries) ...` for every request over
  `SLOW_REQUEST_MS` (200 ms default, `0` disables).
- Connection pool exhausted (4 workers x 10): many slow queries at once; check
  `pg_stat_activity` ([DATA_MAINTENANCE.md](DATA_MAINTENANCE.md)).
- Reference: `test/LOAD_TEST_RESULTS_2026-10-23.md` for what "normal" looks
  like.

### The API is on the wrong database
`health/volumes` -> `database.matches_env: false`: Komodo overrides a `DB_*`
variable, or the host's `.env` is stale. Fix the source and restart.

## After an incident

Write three lines in the pipeline channel (what broke, what fixed it, what
prevents it) and, if the fix was manual, add the symptom to this file.
