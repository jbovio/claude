# Migrations — procedure

How a schema change goes from an idea to the production database. The file
conventions are in `core_database/migrations/README.md`; this guide is the
**process**: who does what, in which order, and how to check it.

## Principles

- The schema is migration-driven and append-only: every change is a new
  `NNN_*.sql` in `core_database/migrations/`, next number (today `007`),
  idempotent (`IF NOT EXISTS` / `OR REPLACE` / `DROP ... IF EXISTS`), ASCII-only
  (decorative Unicode in comments broke pasting into psql).
- **Never edit an applied migration.** Fix forward with the next number.
- **Migrations are applied by hand** on sandbox and production, by the person
  responsible for the database, never by the API, never by Komodo, never by an
  assistant. `run_migrations.py` exists to build a database from zero (local
  cluster, a new site); on an existing database it is a no-op by construction,
  but applying one file with `psql` is the normal path.
- Support scripts (prechecks, rollbacks, data fixes) live in `_support_NNN/`
  next to the migration; the runner ignores every `_`-prefixed folder.
- The API image and the schema move together: a route that needs the new
  column must tolerate its absence until the migration is applied (the
  pattern used by 004: skip the check with an error log), or the deploy order
  below must be respected.

## Roles

| Who | Does |
|---|---|
| Developer | writes `NNN_*.sql`, the `_support_NNN/` scripts, the unit tests, the README rows; proves it on a local throwaway cluster |
| Reviewer | reads the SQL for idempotence, locks and data loss; checks the rollback exists |
| DBA / on-duty pipeline | applies on sandbox, then production, and records it |

## 1. Write

1. Pick the next number (see `migrations/README.md`; `011` as of 2026-12-10)
   and a descriptive name: `011_<what>.sql`.
2. Header comment: ticket, what changes, why, and the rollback path.
3. Only idempotent statements. For data changes use `INSERT ... ON CONFLICT DO
   NOTHING` / `UPDATE ... WHERE <not yet done>`.
4. If a step can be slow on production (an index on a big table, a column
   rewrite), say so in the header and prefer `CREATE INDEX CONCURRENTLY` (which
   cannot run inside a transaction: note that the file must then be applied
   with `psql` and not through the runner).
5. Put rollback and helper SQL in `_support_011/` with the `psql -v ...`
   invocation in their header, like `_support_003/grant_role.sql`.
6. Add the row to `migrations/README.md` and update the "next one is" sentence
   in the package `README.md` and `CLAUDE.md`.

## 2. Prove it locally

On the throwaway PostgreSQL 18 cluster (spare port, never 5432; see
`CLAUDE.md` "Local end-to-end"):

```bash
cd database_GunicornDocker/core_database
python run_migrations.py                      # 001..NNN from zero
python run_migrations.py                      # second run must change nothing
psql ... -f migrations/_support_status/migration_status.sql   # every object present
psql ... -f seed_reference_data.sql
```

Then the API with `DB_*` pointing at the cluster, the affected unit tests
(`python test/test_*.py -v` from `api_database/`) and the relevant example
scripts in `database_examples` (`--dry-run` first).

Also test **applying only the new file on a database built with the previous
chain**, which is what sandbox and production will do:

```bash
psql -h 127.0.0.1 -p <port> -U <user> -d <db> -v ON_ERROR_STOP=1 -f migrations/011_<what>.sql
```

## 3. Review

The reviewer checks, in this order: idempotent on a second run; no `DROP` of
data without a backup step; locks (an `ALTER TABLE ... ADD COLUMN ... DEFAULT`
with a volatile default rewrites the table); every new table has audit columns
and the `updated_at` trigger; new `version.*` / `resource.*` tables follow the
standard shape (DATABASE_SCHEMA.md); the rollback script exists and was run
once locally; README rows updated.

## 4. Apply on sandbox (`asset_sandbox` on `10.100.0.43:5432`, API on port 82)

1. Announce it (who, when, what) in the pipeline channel.
2. Backup first: at least a schema+data dump of the affected schemas, or the
   full-database backup described in [BACKUP_RESTORE.md](BACKUP_RESTORE.md).
   Nothing is applied on a database that cannot be restored.
3. Apply:
   ```bash
   psql -h 10.100.0.43 -U <user> -d <sandbox db> -v ON_ERROR_STOP=1 -f migrations/011_<what>.sql
   ```
   `ON_ERROR_STOP` makes psql quit at the first error. The file is one
   implicit transaction per statement unless it wraps itself in
   `BEGIN; ... COMMIT;`: prefer wrapping, so a failure leaves nothing half
   applied (except `CONCURRENTLY` statements, which cannot be wrapped).
4. Verify: `migration_status.sql`, `\d <new table>`, the query the migration
   was written for.
5. Deploy the API image that uses it (see [DEPLOY_KOMODO.md](DEPLOY_KOMODO.md);
   a change under `core_database/` needs a rebuild), check
   `GET /asset-database/health/volumes` and the API log for errors.
6. Run the example scripts that exercise the change against
   `API_BASE_URL=http://10.100.0.43:82`.
7. Record it (date, file, who, result) in the migration log below.

## 5. Apply on production (`asset_database`, API on port 81)

Same steps, with a fresh backup, outside working hours when the migration
locks or rewrites tables, and only after the sandbox has run the new code for
long enough to trust it (a day of real use is a reasonable default).

## 6. If it fails half way

- With `BEGIN; ... COMMIT;` in the file: nothing was applied. Fix the SQL, new
  number if the broken file was already committed to git and seen by others,
  same number if it never left your machine.
- Without it: run `migration_status.sql` and `\d` to see what exists, then
  either complete by hand the remaining statements (they are idempotent, so
  re-running the file after fixing the failing statement is also fine) or run
  `_support_NNN/rollback.sql` of that migration.
- Never "fix" by editing an already-applied file. If the fix is a schema
  change, it is a new migration with the next free number.

## Existing databases and the baseline

The sandbox has the whole `001`-`027` chain that `001_baseline.sql`
consolidates (2026-11-04); re-running the runner on it is a no-op. Production
stopped at `021` and must be caught up with the archived files first (see
"Production is behind" in the migration log section): the baseline never adds
columns to existing tables. Known harmless drifts (column order in a few tables, one unique
constraint name on `version.assembly_variant_item`, PostgreSQL 16 there vs 18
locally naming NOT NULL constraints) are listed in `migrations/README.md`; a
`pg_dump --schema-only` diff that shows only those is fine.

## Migration log

Keep one line per application on a real database. Local clusters are not
recorded.

| Date | File | Database | Applied by | Notes |
|---|---|---|---|---|
| (before 2026-11-04) | `001`-`027` chain | `asset_sandbox` | — | **verified 2026-11-06** with `migration_status.sql`: every step `applied`. History in `_archive_pre_consolidation_2026-11-04/README.md` |
| (before 2026-11-04) | `001`-`021` only | `asset_database` (production) | — | **verified 2026-11-06**: `022`-`027` are MISSING (resource path index, every ShotGrid id column and index). See "Production is behind" below |
| by 2026-11-10 | `002_project_user_source.sql` | `asset_sandbox` | ? | PIPELINE-2277. **Verified present 2026-11-10** (read-only check); application date and author unknown |
| by 2026-11-10 | `003_user_global_role.sql` | `asset_sandbox` | ? | PIPELINE-2277. Verified present 2026-11-10 |
| by 2026-11-10 | `004_library_project.sql` | `asset_sandbox` | ? | PIPELINE-2277. Verified present 2026-11-10 |
| — | `002`-`004` | `asset_database` (production) | — | **not checked**; apply after the `022`-`027` catch-up. Until `004` is applied the library rule is skipped with an error log; without `002` the ShotGrid membership sync fails |
| ? | `005_library_user.sql` | `asset_sandbox` | ? | PIPELINE-2277 — table found on the sandbox 2026-11-09 (read-only check); production to fill in. Until applied no library exception applies (error log) and `/users/<id>/libraries` answers 503. Then `_support_005/create_share_project.sql` for SHARE |
| ? | `006_library_visibility.sql` | ? | ? | PIPELINE-2277 — fill in; until applied every library is public (error log) and `PUT /libraries/<id>/visibility` answers 503. Needs 005 |
| by 2026-11-11 | `007_tags_and_version_status.sql` | `asset_sandbox` | ? | PIPELINE-2277. Tables found on the sandbox 2026-11-11 (read-only check); production to fill in. Until applied the tag / status routes answer 503 and the catalog has no tags |
| by 2026-11-11 | `008_drop_belongs_project_id.sql` | `asset_sandbox` | ? | PIPELINE-2277. Column found dropped on the sandbox 2026-11-11 (read-only check); production to fill in. Apply only AFTER deploying the API that no longer reads the column |
| ? | `009_entity_is_public.sql` | `asset_sandbox` | ? | PIPELINE-2277. **Not checked** (2026-12-10). `project.shared_project_name()` is fixed to `'public'` while the sandbox's shared project is `SHARE` (`AUTHZ_SHARED_PROJECT=SHARE`): applied without the rename, every `is_public` is `false`. See "009 and the shared project name" below |
| 2026-11-23? | `010_publish_event_log.sql` | `asset_sandbox` | ? | Publish log ([PUBLISH_LOG.md](PUBLISH_LOG.md)). Written and tested on a local cluster 2026-11-23. **Unconfirmed**: [PUBLISH_LOG_GUIDE.md](PUBLISH_LOG_GUIDE.md) reports it applied and backfilled on the sandbox (its SQL recipes were run there) but no read-only check was recorded; the sandbox was unreachable on 2026-12-15. Confirm with the query in "Checking what a database has" (`010_publish_event_log` column). Without it the API publishes normally and skips the log (one error line a minute: `publish log skipped ... apply migration 010`): apply it before or with the PIPELINE-2277 deploy so the publishes are logged from the first one |
| — | `005`-`010` | `asset_database` (production) | — | **Not applied** (production stops at `021`; `002`-`004` not checked). Order and timing: [DEPLOY_KOMODO.md](DEPLOY_KOMODO.md) "Order before pressing Deploy" |

### Production is behind (found 2026-11-06)

`asset_database` stops at `021_texture_set_version`. Missing: `022` (index
`resource.idx_resource_path`), `023`-`027` (`sg_version_id` on every version,
`sg_published_file_id` on `resource.resource`, `sg_id` on every entity, and
their indexes). The code on `main`, which the production Stack runs, reads and
writes those columns (20 files under `core_database/` and the routes). Reads
still answer today only because production holds no assets; the first publish
that carries ShotGrid ids, and any route that selects `sg_version_id`, will
fail with `column ... does not exist`.

**`001_baseline.sql` cannot fix this.** It was generated as full `CREATE TABLE
IF NOT EXISTS` statements and contains no `ALTER TABLE ... ADD COLUMN`: on a
database whose tables already exist it skips them without adding the new
columns, and its `CREATE INDEX` on `sg_*` columns would then error. The
"re-running the runner is a no-op" statement in `migrations/README.md` holds
only for a database that already has the whole chain, as the sandbox does.

Catch-up procedure (the archived files are idempotent: every `ADD COLUMN` and
`CREATE INDEX` carries `IF NOT EXISTS`):

```bash
cd database_GunicornDocker/core_database/migrations/_archive_pre_consolidation_2026-11-04
# 1. backup first (BACKUP_RESTORE.md), 2. announce, 3. then, in order:
for f in 022_resource_path_index.sql 023_sg_version_and_published_file_ids.sql \
         024_representation_sg_version_id.sql 025_branch_sg_version_id.sql \
         026_variant_look_variant_sg_ids.sql 027_remaining_sg_ids.sql; do
  psql -h 10.100.0.43 -U steamroller -d asset_database -v ON_ERROR_STOP=1 -f "$f" || break
done
psql -h 10.100.0.43 -U steamroller -d asset_database -f ../_support_status/migration_status.sql   # all applied
```

Each of `023`-`027` has a `_support_02N/` folder in the archive with its
precheck and rollback; read the precheck before applying. Rehearse the six
files first on a local cluster built with the archived `001`-`021` (apply
those from the archive, not the baseline, to reproduce production's state).
After the catch-up, run the `002`-`004` check below and apply those too if
missing; then production and sandbox are on the same schema and the baseline
really is a no-op on both.

### Checking what a database has

Always connect to the database the Stack uses (`asset_sandbox` on 82,
`asset_database` on 81; `health/volumes` -> `database.connected.name`). A
third database on the same server, `asset_Db`, has no schema at all (every
row MISSING down to `asset.asset`) and no Stack points at it: it is not
production.

```bash
psql -h 10.100.0.43 -U steamroller -d asset_database -f _support_status/migration_status.sql
```

`migration_status.sql` covers the archived `001`-`027` chain only. For the
post-baseline migrations, run this on the same connection:

```sql
SELECT current_database() AS db,
       EXISTS (SELECT 1 FROM information_schema.columns
                WHERE table_schema = 'project' AND table_name = 'project_user'
                  AND column_name = 'source')                      AS "002_project_user_source",
       to_regclass('"user".user_global_role') IS NOT NULL         AS "003_user_global_role",
       to_regclass('library.library_project') IS NOT NULL         AS "004_library_project",
       to_regclass('library.library_user') IS NOT NULL            AS "005_library_user",
       EXISTS (SELECT 1 FROM information_schema.columns
                WHERE table_schema = 'library' AND table_name = 'library'
                  AND column_name = 'visibility')                  AS "006_library_visibility",
       to_regclass('type.version_status') IS NOT NULL             AS "007_tags_and_version_status",
       NOT EXISTS (SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'asset' AND table_name = 'asset'
                      AND column_name = 'belongs_project_id')      AS "008_drop_belongs_project_id",
       EXISTS (SELECT 1 FROM information_schema.columns
                WHERE table_schema = 'assembly' AND table_name = 'assembly'
                  AND column_name = 'is_public')                   AS "009_entity_is_public",
       to_regclass('audit.publish_event') IS NOT NULL             AS "010_publish_event_log";
```

### 009 and the shared project name

`009` hardcodes the shared project's name in `project.shared_project_name()`
as `'public'`, and its triggers set `is_public` from the links to the project
of that name. The API finds the shared project by `AUTHZ_SHARED_PROJECT`
(Komodo: `SHARE` on both Stacks, 2026-11-10). The two must name the same
project. `is_public` is a record only (no access depends on it), but the Asset
Library's Public / Private switch shows it, so a mismatch shows every entity
as private.

- **Sandbox** (has `SHARE`): apply `009`, then
  `_support_009/rename_share_to_public.sql` (report only, read it, then
  `-v apply=1`; it also runs `project.refresh_is_public()`), then set
  `AUTHZ_SHARED_PROJECT=public` in `dev_api_database` and Deploy, in the same
  sitting: between the rename and the Deploy the API finds no shared project
  and the public entities are seen only through their other projects.
- **Production** (no shared project yet): create it with the final name from
  the start, `_support_005/create_share_project.sql -v name=public`, and set
  `AUTHZ_SHARED_PROJECT=public` in `api_database` before its PIPELINE-2277
  Deploy. No rename needed.
- Check: `SELECT project.shared_project_name(), (SELECT id FROM project.project
  WHERE name = project.shared_project_name());` gives a non-null id.

Record the result in the log above. (To do: fold these checks into
`_support_status/migration_status.sql` so one script answers everything.)

### Open questions
- When is the production catch-up (`022`-`027`) scheduled, and who runs it?
- Which of `002`-`004` are applied on `asset_database`? (`asset_sandbox` has
  the three, checked 2026-11-10.)
- Is `009` applied on `asset_sandbox`, and was `SHARE` renamed to `public`
  there? (Not checked as of 2026-12-10; run the check query above.)
- Is `010` applied and backfilled on `asset_sandbox`? The publish log guide
  says so (2026-11-23), the log above has no recorded check. Same query.
- Is there a maintenance window for production, and who is told before a
  migration that locks tables?
