# Backup and restore

Nothing is documented or, as far as the repository shows, automated today. This
is the biggest gap in the operation of the asset database: the files live in
Nextcloud (which has its own versioning), but the **database is the only record
of which file is which version of what**. Losing it means re-cataloguing the
storage by hand.

**Parked on 2026-11-06**: the policy below is a proposal nobody has reviewed
yet. Until then there is no backup of `asset_database` or `asset_sandbox` that
this repository knows about; ask IT whether the PostgreSQL container's volume
is included in a host-level backup.

## Decisions to take (open questions)

| Question | Proposal |
|---|---|
| Where does the backup run? | On the PostgreSQL host (`10.100.0.43`), as a cron / scheduled task, not inside the API container |
| How often? | Daily full dump of each database (sandbox and production); production also hourly WAL archiving if point-in-time recovery is wanted |
| Where is it stored? | A different machine or share than the database host, with a copy off-site (Nextcloud is acceptable only if the backup is encrypted) |
| Retention | 7 daily, 4 weekly, 12 monthly |
| Format | `pg_dump -Fc` (custom, compressed, restorable table by table with `pg_restore`) plus a `--schema-only` plain dump for diffs |
| Who is alerted when it fails? | the pipeline channel; a backup that nobody checks is not a backup |
| Restore drill | once per quarter, into the local throwaway cluster, run the examples against it |

## Dump (proposal)

```bash
# full, compressed, one file per database
pg_dump -h 10.100.0.43 -U <backup user> -Fc -f asset_database_$(date +%F).dump <db>
# schema only, for review and diffs
pg_dump -h 10.100.0.43 -U <backup user> --schema-only -f asset_database_$(date +%F).schema.sql <db>
```

Use a dedicated read-only PostgreSQL role for backups (see
[PERMISSIONS.md](PERMISSIONS.md), layer 3), never the API's credentials.

## Restore

**Into a fresh database (drill, or a new site)**
```bash
createdb -h <host> -U <superuser> <new db>
pg_restore -h <host> -U <superuser> -d <new db> --no-owner --role=<DB_USER> asset_database_<date>.dump
psql -h <host> -U <DB_USER> -d <new db> -f migrations/_support_status/migration_status.sql
```
Then point a local API at it (`DB_*` in the environment) and run a read
example. The restore must be done with the same or a newer PostgreSQL major
version than the source.

**Over the live database (disaster)**
Stop the API and the `sgsync` container first (they hold connections and would
write during the restore), restore into a new database name, verify, then
switch `DB_NAME` in `.env` and restart. Never restore in place over the only
copy.

## Before every migration or large data fix

A fresh `pg_dump -Fc` of the target database, kept until the change has been
in use for a week. Required by [MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md).

## What is NOT covered by a database backup

- The files on the storage (Nextcloud handles them).
- `.env` and the Komodo configuration: keep a copy of both with the backups,
  encrypted.
- The SRA auth server and ShotGrid: external; the database can be rebuilt from
  them for users, projects and memberships via the sync.
