# Data maintenance

Removing assets, cleaning test data, finding orphans and watching the size of
the database. Everything here **writes**: back up first
([BACKUP_RESTORE.md](BACKUP_RESTORE.md)), dry-run first, and never run it on
production without saying so.

## Deleting an asset and everything under it

The database refuses ad-hoc `DELETE`s that would leave children behind
(foreign keys) or an asset without a project (the `asset_project` orphan
guard). The supported path is the cascade function from the baseline:

```sql
SELECT * FROM asset.validate_delete_asset_cascade(<asset_id>);   -- what would go, nothing deleted
SELECT * FROM asset.delete_asset_cascade(<asset_id>);            -- deletes, returns counts
```

Wrappers:
- `core_database/quick_delete_asset.py` (`delete_asset(asset_id, confirm=True)`,
  interactive when run directly).
- `core_database/services/` `TestCleanupService` (`delete_asset_cascade(asset_id,
  dry_run=True)`, `delete_multiple_assets`, `delete_orphaned_resources`,
  `list_asset_related_data`); documented in `services/README_TestCleanup.md`.
  It needs an explicit `commit()`.

Rules:
- Files on the storage are **not** touched: the database forgets the versions,
  the files stay. Decide separately whether to archive or delete them.
- Deleting an asset that an assembly, shot or sequence uses as an item fails
  on the foreign key by design. Republish the recipe without it first.
- `created_by` / audit rows are gone with the asset; if a record is needed, export
  the asset's summary (`GET /asset-database/assets/<id>` and its versions)
  before deleting.

## Orphans

- `asset.orphaned_assets` (view): assets left with no project association.
  Should be empty; a row means a bypassed guard (TRUNCATE) or a manual delete.
- Resources no version points at: `TestCleanupService.delete_orphaned_resources(dry_run=True)`.
- Published file records whose file is missing on disk:
  `GET /asset-database/health/volumes?sample=200` lists `missing_examples`;
  for a full scan write a one-off script over `resource.resource` joined to its
  library root (the health route's `_SAMPLE_SQL` is the template).

## Test data

`core_database/reset_test_data.sql` wipes every asset / version / resource /
representation table and restarts the ids, **keeping** `"user"`, `project`,
`library` and `type.asset_type`. It is for the local cluster and, with care, the
sandbox. It must never reach production: there is no guard in the file itself.

```bash
psql -h 127.0.0.1 -p <port> -U <user> -d <db> -f reset_test_data.sql
psql ... -f seed_reference_data.sql      # if the reference data is needed again
```

The example scripts create assets named `cube`, `rock`, and the `lv_*`,
`singleAssembly`, `singleShot`, `singleSequence` sets; on the sandbox, clean
them with the cascade function by name, not with the reset script.

## Reference data

`seed_reference_data.sql` holds the libraries (`pipeline`, the test libraries),
asset types, a seed project and users for a fresh database. On sandbox and
production users and projects come from the ShotGrid sync; libraries and asset
types are added by hand with plain `INSERT`s (idempotent, `ON CONFLICT DO
NOTHING`), recorded as a `_support_*` script or a migration when they must
exist everywhere.

## Size and health of the database

```sql
-- biggest tables
SELECT n.nspname||'.'||c.relname AS table, pg_size_pretty(pg_total_relation_size(c.oid)) AS size
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE c.relkind = 'r' AND n.nspname NOT IN ('pg_catalog','information_schema')
 ORDER BY pg_total_relation_size(c.oid) DESC LIMIT 20;
-- whole database
SELECT pg_size_pretty(pg_database_size(current_database()));
-- bloat / vacuum status
SELECT schemaname, relname, n_dead_tup, last_autovacuum, last_autoanalyze
  FROM pg_stat_user_tables ORDER BY n_dead_tup DESC LIMIT 20;
-- connections (API: up to 4 workers x 10 pool connections)
SELECT usename, application_name, state, count(*) FROM pg_stat_activity GROUP BY 1,2,3;
```

Autovacuum is enough for the current volume (the 2026-10-23 load test report
in `test/` has the numbers). Revisit when a table passes a few million rows
(`resource.resource` and the `*_resource` junctions grow fastest).

## Open questions
- Who may delete on production, and is a ticket required?
- Policy for the files of deleted versions (archive after N days? never?).
- A periodic report (orphans, missing files, size) sent to the pipeline
  channel: worth a small script on the Komodo host.
