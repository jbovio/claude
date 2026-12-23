# Publish log: how to use it

**What this is about:** finding out what was published in the asset database:
who published, when, which asset and variant, which versions it created, which
files it registered, and why a publish was refused.

**When you need it:**
- an artist asks "did my publish go through?";
- a file or thumbnail shows up and you want to know where it came from;
- something looks wrong in the Asset Library and you want the history of an
  asset;
- you want a list of everything published in a period.

The design, the API integration, migration `010` and the maintenance scripts
are in [PUBLISH_LOG.md](PUBLISH_LOG.md). This guide is about **reading** the
log.

## What is in the log

One row per publish request (`POST /asset-database/publish/<kind>`). The
`/validate` dry runs are not recorded.

| Field | Meaning |
|---|---|
| `created_at` | When. For a committed publish, the same time as every version and file it created |
| `outcome` | `committed` (it went in), `rejected` (4xx: validation or permissions), `failed` (5xx: unexpected error) |
| `publish_kind` | `models`, `shading`, `look`, `rig`, `light`, `motion`, `assembly`, `shot`, ... |
| `user_email` | Who published |
| `entity_type`, `entity_name`, `variant_name` | What: asset / assembly / shot / sequence, and the variant |
| `project_name`, `library_name` | Published for which project, into which library |
| `versions` | Every version it created, e.g. `variant_version v010, binding_version v004, ...` |
| `resource_ids` / `resources` | The files it registered (type + path) |
| `error` | Why a `rejected` / `failed` publish was refused |
| `request_id` | The id of the request. Artists see it in the error message of the publish tool (`... (request_id 61f2...)`) |
| `request_body` | What the tool sent, exactly (only the detail view, see [Permissions](#permissions)) |
| `client_info` | Which tool and machine, when the tool sends it |
| `backfill` | `true` for publishes made **before** the log existed, rebuilt afterwards from the database (see [Limits](#limits)) |

## Where to look

| Where | For whom | Status (2026-11-23) |
|---|---|---|
| [Asset Library: History](#asset-library-history) | Supervisors and admins, one asset at a time | Needs the new API and page deployed |
| [SQL](#sql) | Anyone with database access | Where `010` is applied (sandbox: reported applied and backfilled 2026-11-23, not re-checked; production: not applied) |
| [API](#api) | Tools, scripts, `curl`, a browser | Needs the new API deployed |
| [Python](#python) | Scripts, Maya / Blender consoles | Needs the new API and `client_database` |

### Asset Library: History

Open an asset, then go to **Details**, **History** (under *Versions*). It is
visible only to **supervisors** of the asset's projects and **global admins**.

- One row per publish of the asset (every variant), newest first.
- The dot shows the outcome: **green** committed, **amber** rejected, **red**
  failed.
- Each row shows the kind and variant, then the main version it created and how
  many versions, or the error of a refused publish, then when and who.
- **rebuilt** marks a publish rebuilt by the backfill.
- Hover a row to see every version and the request id.
- **Click a row** to see the files it registered. **Click a file** to copy its
  path.
- **Show older** loads 15 more.

### SQL

pgAdmin or `psql` on the database (`asset_sandbox` / `asset_database`).
Read-only queries, safe to run.

**The latest publishes:**

```sql
SELECT created_at, outcome, publish_kind, user_email, entity_name, variant_name, project_name
FROM audit.publish_event
ORDER BY created_at DESC
LIMIT 50;
```

**The history of one asset:**

```sql
SELECT created_at, outcome, publish_kind, user_email, variant_name,
       (SELECT string_agg(v->>'table' || ' v' || lpad(v->>'version', 3, '0'), ', ')
          FROM jsonb_array_elements(versions) v) AS versions,
       error
FROM audit.publish_event
WHERE lower(entity_name) = lower('testScarabA')
ORDER BY created_at DESC;
```

**The files of the latest publishes** (one line per file):

```sql
SELECT e.created_at, e.publish_kind, e.user_email, e.entity_name, e.variant_name,
       r.type, r.path
FROM (SELECT * FROM audit.publish_event ORDER BY created_at DESC LIMIT 10) e
LEFT JOIN LATERAL unnest(e.resource_ids) AS rid(id) ON true
LEFT JOIN resource.resource r ON r.id = rid.id
ORDER BY e.created_at DESC, r.type, r.path;
```

A file with empty `type` and `path` was deleted after the publish.

**Which publish registered a file:** from its path, or from its resource id.

```sql
SELECT e.created_at, e.publish_kind, e.user_email, e.entity_name, e.variant_name, e.versions
FROM resource.resource r
JOIN audit.publish_event e ON e.resource_ids @> ARRAY[r.id]
WHERE r.path LIKE '%/testScarabA/default/looks/default/hero/materials/binding_v004.png';
```

**What was refused or failed recently:**

```sql
SELECT created_at, outcome, http_status, publish_kind, user_email, entity_name, error, request_id
FROM audit.publish_event
WHERE outcome <> 'committed' AND created_at >= now() - interval '7 days'
ORDER BY created_at DESC;
```

**Publishes per person in a period:**

```sql
SELECT user_email, publish_kind, count(*)
FROM audit.publish_event
WHERE outcome = 'committed' AND created_at >= '2026-11-01'
GROUP BY 1, 2 ORDER BY 1, 3 DESC;
```

**Ready-made script with filters**, in
`core_database/migrations/_support_010/`:

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -h <host> -U steamroller -d asset_sandbox -v asset=testScarabA -f publish_history.sql
```

The filters are optional and can be combined:
- `-v asset=`
- `-v email=`
- `-v since=YYYY-MM-DD`
- `-v resource_id=`
- `-v outcome=`
- `-v limit=` (default 200)

### API

`GET` requests with the usual SRA token (the same as the other routes).

```
GET /asset-database/publish-log?limit=50
GET /asset-database/publish-log?entity=testScarabA
GET /asset-database/publish-log?user=someone@steamrollerstudios.com&since=2026-11-01
GET /asset-database/publish-log?outcome=rejected&since=2026-11-20
GET /asset-database/publish-log?resource_id=14875
GET /asset-database/publish-log?limit=20&resources=1
GET /asset-database/publish-log/<request_id>
```

Filters for the list:

| Filter | Meaning |
|---|---|
| `entity` (or `asset`) | Asset / assembly / shot / sequence name |
| `entity_type` + `entity_id` | One exact entity |
| `user` | Email of who published |
| `project_id`, `library_id` | Project, library |
| `kind` | `models`, `shading`, ... |
| `outcome` | `committed`, `rejected`, `failed` |
| `resource_id` | The publish that registered that file |
| `since`, `until` | Dates (`2026-11-01` or a full timestamp); `until` is exclusive |
| `backfill` | `1` only the rebuilt rows, `0` only the rows written live |
| `resources=1` | Add the files (type + path) of each publish |
| `limit` | 1-500, default 50 |

What the list returns:
- `{"items": [...], "next": {...} | null}`, newest first;
- for the next page, send `next` back (`before` + `before_id`) with the same
  filters;
- the detail route (`/<request_id>`) always includes the files, and the
  `request_body` when you may read it.

Errors:

| Code | When |
|---|---|
| `400` | A filter is malformed (the message says which) |
| `403` | No token, with permissions enforced |
| `404` | Unknown id, or a row you may not see |
| `503` | Migration `010` is not applied on that database |

### Python

With `client_database` (`API_BASE_URL` set, as for the other clients):

```python
from steamroller.tools.client import PublishLogClient

log = PublishLogClient.from_env()

# latest publishes
for e in log.history(limit=20):
    print(e)          # created_at outcome kind entity/variant by user: versions

# one asset, with the files of each publish
for e in log.history(entity="testScarabA", resources=True):
    print(e)
    print(e.resources_text())

# which publish registered a file
log.history(resource_id=14875)

# what an artist's failed publish sent (request id from their error message)
entry = log.get("61f25496-3d2d-4b4e-92a2-b5115a5df4f1")
print(entry.error, entry.request_body)

# everything since a date, page by page
for e in log.iter_all(since="2026-11-01", outcome="committed"):
    ...
```

`history()` and `iter_all()` take the same filters as the API, as keyword
arguments (`backfill=True / False`, `resources=True`).

## Common questions

**"Did my publish go through?"** Look for the artist's email in History or in
the API / SQL, around the time of the publish:
- `committed` means it is in the database;
- `rejected` / `failed` means it is not, and `error` says why;
- no row at all means the request never reached the API (network, tool
  crashed before sending) or it was a `/validate` dry run.

**"An artist sent me an error with a request_id."** Use
`GET /asset-database/publish-log/<request_id>` or `log.get(...)`. It shows the
error, what the tool sent (`request_body`) and from which machine
(`client_info`).

**"Where does this file / thumbnail come from?"** Filter by `resource_id`, or
by path in SQL (see above). The answer is the publish, the person, the date
and the versions it belongs to.

**"Which version did they publish into?"** `versions` lists every version the
publish created. The main one is `variant_version` (assets),
`assembly_variant_version`, `shot_variant_version`, etc.

**"Why doesn't the Asset Library card show the new thumbnail?"** The card shows
the thumbnail linked to the **variant version**, from the newest version that
has one. Open the publish's files (History, or `resources=1`):
- if its thumbnail is registered on a look representation or a binding, it
  belongs to that preview, not to the card;
- the publish has to send a thumbnail in `variant_resources` for the card to
  change.

## Permissions

With permissions enforced (`AUTHZ_MODE=enforce`):

| Who | Rows they see | `request_body` |
|---|---|---|
| Global admin | All | All |
| Supervisor of a project | The rows of their projects, plus their own | Their projects' rows, and their own |
| Publisher / viewer of a project | The rows of their projects, plus their own | Only their own |
| No token | Nothing (`403`) | — |

Rows of a library hidden from the user (private library, or a `none`
exception) are left out. In the Asset Library, the History section is shown
only to supervisors and admins. SQL access is whatever the database account
allows: the log has no extra protection there.

## Limits

- **Publishes before the log** (before migration `010` and the new API) were
  rebuilt by the backfill. They are marked `backfill` / **rebuilt** and differ
  from live rows:
  - they have no `request_body`, `error`, `client_info` or `http_status`;
  - publishes that were refused or failed before the log were never recorded;
  - assets or versions deleted before the backfill left nothing to rebuild;
  - the user is the one recorded on the data (`created_by`); the names are the
    names at the time of the backfill.
- **Deleted files:** the log keeps the resource ids. A file deleted later shows
  as missing (`missing: true`, empty path).
- **Deleted assets:** their log rows stay (that is the point of the log), with
  the names they had.
- **Rows never change.** The log cannot be edited. Rows are removed only by the
  retention script (see [PUBLISH_LOG.md](PUBLISH_LOG.md), "Retention").
- **`/validate`** (dry run) calls are not recorded.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| API answers `503` "apply migration 010" | Migration `010` not applied on that database | Apply it ([MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md)) |
| History says "Publish history not available" | `503` above, or the API refused the request, or an API without the log route | Check `GET /asset-database/publish-log?limit=1` with your token |
| History section missing | You are not supervisor of the asset's projects nor admin, or "View as" is previewing another role | Check your roles in the user panel (top right) |
| A recent publish is missing | The API that writes the log is not deployed yet (only backfilled rows exist), or the request never reached the API | Check `backfill=0` rows exist; check the API log for the request id |
| Every row says `identity_source: client` | The API runs with `AUTH_MODE=off`, or the tool sends no token | Expected without tokens; the user is the `user_id` the tool sent |
| `client_info` empty | The tool uses an older `client_database` | Update `client_database`; set `SRS_CLIENT_NAME` in the tool's environment to name it |
