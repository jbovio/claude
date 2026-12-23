# Publish log (`audit.publish_event`)

**What this is about:** a permanent record of every publish request sent to the
asset database API: who published, when, into which project and library, what
it published, which versions and resources it created, and whether it
committed, was rejected or failed.

**When you need it:** to answer "who published this, and into which version?",
"what did this person publish last week?", "why did this publish fail?", or to
investigate data that was later deleted.

**Just want to use it?** See [PUBLISH_LOG_GUIDE.md](PUBLISH_LOG_GUIDE.md). This
document is the design and the operations side.

**Status: implemented, not deployed** (2026-11-23).
- Migration `010_publish_event_log.sql` is **not applied** on production. On
  the sandbox it is reported applied and backfilled (2026-11-23, see
  [PUBLISH_LOG_GUIDE.md](PUBLISH_LOG_GUIDE.md)) but not confirmed by a recorded
  check: see the `010` row of the log in
  [MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md).
- The API writes the rows (`app/publish_log.py`, hooked in
  `app/routes/publish.py` and `app/__init__.py`), and `client_database` sends
  `X-SRS-Client`. Not deployed yet.
- Checked end to end on a local PostgreSQL 18 cluster and local API on
  2026-11-23. Without `010`, publishes work and the API logs
  "apply migration 010" once. With `010`:
  - the `primitive` cube look and sphere models each left one `committed` row
    whose `resource_ids` are exactly the resources their transaction created
    (17/17 and 12/12);
  - a bad `publish/shading` body left one `rejected` row (400, error text,
    `X-Request-Id`);
  - a `/validate` call left nothing.

## Open questions

1. **Keep the whole request body?** The design stores it (`request_body`, a few KB
   per publish; UDIM-heavy looks are the largest). The alternative is a trimmed
   copy without the resource lists. Proposed: keep it whole, with a size cap
   (see the API section).
2. **Retention.** How long to keep rows, if limits are needed at all. Proposed: keep
   everything; `_support_010/purge_before.sql` exists for when a limit is
   decided.
3. **Rejected and failed attempts.** Logging them helps support ("my publish
   didn't work"), but a script stuck in a loop can fill the table. Proposed:
   log them; revisit if the volume becomes a problem.
4. **Backfill.** Done as `_support_010/backfill_from_audit_columns.sql`; see
   [Backfill](#backfill-the-publishes-before-the-log). Still to decide: whether
   to run it on the sandbox and on production.
5. **Other writes.** Curation (status, tags, project links) and deletes
   (`delete_asset_cascade`) are not publishes. Should they get their own log, or
   a more generic `audit.event`? Out of scope for `010`.
6. **Database roles.** The API connects as the table owner, so the append-only
   triggers stop mistakes, not a determined owner. A separate role with only
   `INSERT` / `SELECT` on `audit` would make this stronger, but it depends on how
   the roles are set up on DOCKER-02.

## Design

### Why not just the audit columns

Every table already has `created_by` / `created_at`. That is how the publishes
of a user can be found today. But those columns only describe **what still
exists**:

- deleting an asset or a version removes its rows, and with them the record
  of who published it;
- `modified_by` keeps only the last change;
- a publish that was refused or failed leaves nothing, because the transaction
  rolls back;
- nothing records which tool or machine sent the request, or what it asked for.

### The table

One row per publish request (`POST /asset-database/publish/<kind>`). The
`/validate` dry runs are not logged.

| Column | Meaning |
|---|---|
| `request_id` | One id per HTTP request. Also printed in the API log line, to match the two |
| `endpoint`, `publish_kind` | `/asset-database/publish/shading`, `shading` |
| `outcome`, `http_status`, `error`, `duration_ms` | `committed` / `rejected` (4xx) / `failed` (5xx) |
| `user_id`, `user_email`, `identity_source` | Who. `token` = from a verified SRA token; `client` = the `user_id` the client sent (no token); `none` |
| `project_*`, `library_*`, `entity_*`, `variant_name` | Where it went and what it published, as **snapshots** (ids + names) |
| `versions` | `[{"table": "variant_version", "id": 1150, "version": 10}, ...]`: every version the publish created |
| `resource_ids` | The `resource.resource` ids it registered (GIN index: "which publish registered resource N?") |
| `request_body` | The body as received, after the token user replaced `user_id` |
| `client_address`, `user_agent`, `client_info` | The caller. `client_info` comes from an optional `X-SRS-Client` header (tool, version, host) |
| `created_at`, `created_by` | For committed rows, `created_at` is the **publish transaction time**: the same `created_at` as every version, resource and link the publish wrote |

Design choices:

- **No foreign keys**, and names are stored next to ids. The log has to survive
  the deletion or renaming of what it describes, and must never block a delete.
- **Committed rows are written inside the publish transaction.** The row exists
  if and only if the publish committed. A publish never commits without its
  log row, and the log never shows a publish that rolled back.
- **Append-only.** Triggers refuse `UPDATE`, `DELETE` and `TRUNCATE`. The only
  exception is `DELETE` / `TRUNCATE` in a session that sets
  `audit.allow_purge = 'on'`, which only `_support_010/purge_before.sql` does.
  `UPDATE` is always refused.
- **Own schema `audit`**, so the log is kept apart from the catalog data and
  can get its own grants later (open question 6).
- Convention exception: no `updated_at` / `modified_by` (the rows never change).

## API integration

`api_database/app/publish_log.py`, hooked in two places:

1. **Request id.** A `before_request` hook gives every publish request
   `g.request_id`, returned as `X-Request-Id` (exposed to CORS). It is
   registered **before** the auth hook, so a publish refused there (401) is
   logged too. `client_database` adds the id to its `ApiError` message, so the
   artist's error can be quoted.
2. **Committed rows.** `routes/publish.py` `_LibraryChecked.checked()` wraps
   every `publish_*` call **inside the route's transaction**. After the
   library checks pass, it calls `publish_log.record_committed()` on the
   service's connection:
   - `versions` and `resource_ids` come from walking the result
     (`publish_log.collect()`): every `<x>_version` dict with `id` + `version`,
     and every `<x>_resource_ids` list. The walker skips what the publish only
     points at: `items`, `tracks`, `composition`, `*_composition`, `pinned_*`,
     plural `*_versions` lists, `materials`, and the pinned `binding_version`
     of the `look` branch.
   - project, library and user names come from one lookup by id.
   - If the insert fails, the publish fails: no publish commits without its
     row. When the table is missing (migration `010` not applied), it is
     checked with `to_regclass`, which cannot break the transaction. Logging is
     skipped with one error line, and the check is repeated every 60 s.
3. **Rejected / failed rows.** An `after_request` hook writes a row for every
   4xx / 5xx answer of a publish route, on its own pooled connection after the
   rollback. The error text comes from the JSON answer. A failure to write is
   logged and never changes the answer.
4. **Identity.** `identity_source = token` when the user comes from a verified
   SRA token (the route already replaces the body's `user_id` with it), and
   `client` when it is the `user_id` the client sent. With `AUTH_MODE=off`
   every row is `client`.
5. **Body size cap.** `request_body` is stored up to 256 KB. A larger body is
   stored as `{"_truncated": true, "bytes": n, "keys": [...]}`.
6. **Client header.** `client_database` (`http.py`) sends
   `X-SRS-Client: client_database/<REZ_CLIENT_DATABASE_VERSION> tool=<SRS_CLIENT_NAME or script> host=<hostname>`
   on every request.
7. **Read route.** `GET /asset-database/publish-log` and
   `/publish-log/<request_id>` (`app/routes/publish_log.py`), and
   `PublishLogClient` in `client_database`. See
   [Reading it through the API](#reading-it-through-the-api). The Asset
   Library shows it as **History** in the Details panel, to supervisors of the
   entry and admins only (asset_library README, "Roles").

Tests:
- `test/test_publish_log.py`: the walker on one fixture per result shape, the
  entity, the body cap and the paths.
- `test/test_authz_library.py`: a refused publish writes no committed row; an
  allowed one asks for it.
- The end-to-end check in the status above.

## Rollout

1. Apply `010_publish_event_log.sql` on the sandbox (by hand; see
   [MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md)). Harmless before the API
   writes to it.
2. Deploy the API with the log on DEV, publish, check the rows with
   `_support_010/publish_history.sql`.
3. Production: apply `010`, then deploy.

Rollback: deploy an API without the log first, then `_support_010/rollback.sql`
(it drops the table and **the history in it**).

## Reading it through the API

```
GET /asset-database/publish-log?entity=testScarabA&limit=20
GET /asset-database/publish-log?user=<email>&since=2026-11-01&outcome=rejected
GET /asset-database/publish-log?resource_id=14864          # the publish that registered it
GET /asset-database/publish-log?backfill=0                 # only the rows the API wrote
GET /asset-database/publish-log?limit=20&resources=1       # with the files of each publish
GET /asset-database/publish-log/<request_id>               # one row, with its files and request_body
```

- **Filters:** `entity` (alias `asset`), `entity_type`, `entity_id` (with
  `entity_type`: one exact entity, as the Asset Library asks), `user` (email),
  `project_id`, `library_id`, `kind`, `outcome`, `resource_id`, `since`,
  `until`, `backfill`, `limit` (1-500, default 50).
- **Answer:** `{"items": [...], "next": {"before", "before_id"} | null}`, newest
  first. Pass `next` back as query parameters to get the next page. List rows
  carry no `request_body`; each has `backfill: true/false`.
- **Files:** with `resources=1` (always on the detail route) each row has
  `resources: [{id, type, path}]`, read from `resource.resource` by its
  `resource_ids` in one query per page, sorted by type and path. A resource
  deleted since is `{id, type: null, path: null, missing: true}`: the log
  keeps only the id.
- **Permissions** (`AUTHZ_MODE=enforce`): admins see everything. Others see the
  rows of the projects they have a role in plus their own publishes, minus the
  libraries hidden from them. The `request_body` goes only to admins, to
  whoever published it, and to supervisors of the row's project. Otherwise it
  is `null` with `request_body_hidden: true`. A row the caller may not see
  answers `404`, like a missing one. Anonymous callers get `403`. `log` serves
  everything and logs what enforce would hide; `off` serves everything.
- **Before migration `010`:** `503`.

From Python (`client_database`):

```python
from steamroller.tools.client import PublishLogClient
log = PublishLogClient.from_env()
for e in log.history(entity="testScarabA", limit=10):
    print(e)                     # created_at outcome kind entity/variant by user: versions
log.history(resource_id=14864)   # which publish registered it
log.get(request_id).request_body
for e in log.history(entity="testScarabA", resources=True):
    print(e); print(e.resources_text())   # type + path of every file it published
for e in log.iter_all(user="someone@steamrollerstudios.com", since="2026-11-01"):
    ...
```

Checked 2026-11-23 against a local API: filters, `backfill`, `resource_id`,
paging one row at a time, the detail with its body, `400` on a bad filter,
`404` on an unknown id, `resources=1` (12 files for a `models` publish, none
without the flag). Permission rules and the files: `test/test_publish_log_route.py`.

## Queries (SQL)

`_support_010/publish_history.sql`, read-only, every filter optional:

```bash
psql -v asset=testScarabA -f publish_history.sql
psql -v email=someone@steamrollerstudios.com -v since=2026-11-01 -f publish_history.sql
psql -v resource_id=14864 -f publish_history.sql      # which publish registered it
psql -v outcome=rejected -f publish_history.sql
```

Each row shows when, outcome, kind, user, entity / variant, project, library,
the versions created (`variant_version v010, binding_version v004`), the number
of resources, the error and the request id.

## Backfill: the publishes before the log

`_support_010/backfill_from_audit_columns.sql` rebuilds the publishes made
before the API wrote the log, from the data that still exists. A publish is
one transaction, and `created_at` defaults to the transaction time. So every
version it created shares the same `(created_at, created_by)`, and each such
group of `version.*` rows becomes one `committed` row:

- **who / when:** `created_by` (+ its email), the group's `created_at`;
- **versions:** every `version.*` row of the group;
- **resource_ids:** the resources with the same pair;
- **entity / variant, project / library:** from the group's root version
  (`variant_version`, `assembly_variant_version`, `shot_variant_version`, ...);
- **`publish_kind`:** guessed from the tables (`shading` when there is a
  `binding_version`, `models` for a `model_version`, ...);
- **how to tell them apart:** `endpoint = 'backfill'`, and `client_info` says
  so; `request_body` / `error` are empty.

```bash
psql -f backfill_from_audit_columns.sql                       # report only (rolled back)
psql -v apply=1 -f backfill_from_audit_columns.sql            # write the rows
psql -v before=2026-11-24 -v apply=1 -f backfill_from_audit_columns.sql
```

- **Safe to re-run:** a group that already has a row with the same
  `created_at` + `created_by` (from the API or from a previous run) is skipped.
- **Unknown groups:** groups that match no publish shape (a lone
  `representation_model_version`, `texture_version`... from data fixes or CRUD
  routes) are kind `unknown`. They are left out unless you pass
  `-v include_unknown=1`, and the report counts them. Groups with resources but
  no version are not publishes and are only counted.
- **Limits:** only what still exists (deleted assets / versions left nothing);
  refused or failed attempts left nothing; names are today's names.

Read-only preview on `asset_sandbox`, 2026-11-23, with the log empty:
**820 publishes** would be rebuilt, between 2026-08-26 and 2026-11-23:

| Kind | Publishes |
|---|---|
| `shading` | 607 |
| `models` | 206 |
| `look` | 5 |
| `light` | 1 |
| `motion` | 1 |

Another 39 `unknown` groups (2026-08-26 and 2026-10-28) are left out by default.
Checked on the local harness: the rebuilt row of a publish has the same
versions and `resource_ids` as the one the API wrote, and a second run writes
nothing.

## Retention

`_support_010/purge_before.sql` is the only way to remove rows. Without `-v apply=1` it
only reports.

```bash
psql -v before=2025-01-01 -f purge_before.sql
psql -v before=2025-01-01 -v apply=1 -f purge_before.sql
```

## Files

| File | Role |
|---|---|
| `core_database/migrations/010_publish_event_log.sql` | Schema `audit`, table, indexes, append-only triggers |
| `core_database/migrations/_support_010/publish_history.sql` | Read-only history query |
| `core_database/migrations/_support_010/purge_before.sql` | Retention (report, or delete with `apply=1`) |
| `core_database/migrations/_support_010/backfill_from_audit_columns.sql` | Rebuild the older publishes from the audit columns (report, or write with `apply=1`) |
| `core_database/migrations/_support_010/rollback.sql` | Drops the log (destroys its history) |
| `api_database/app/publish_log.py` | Writes the rows (committed / rejected / failed), request id |
| `api_database/app/routes/publish.py` | Calls `record_committed()` inside the publish transaction |
| `test/test_publish_log.py` | Unit tests of the walker and helpers |
| `api_database/app/routes/publish_log.py` | `GET /publish-log` and `/publish-log/<request_id>` (read side, permissions) |
| `test/test_publish_log_route.py` | Unit tests of the read routes (filters, paging, permissions) |
| `client_database/.../client/publish_log_client.py` | `PublishLogClient` / `PublishLogEntry` |
| `client_database/.../client/http.py` | Sends `X-SRS-Client`; quotes `X-Request-Id` in `ApiError` |
