# Operations guides — asset database

Guides for running, maintaining and administering the asset database stack
(PostgreSQL + `api_database` containers + the clients that use them). They are
written for whoever is on duty, not only for the person who wrote the code.

Design documents (why the data model is what it is) stay one level up in
`docs/`; this folder is about **how to operate** what exists. The reference of
every route and variable stays in the package `README.md`.

Official language of every document: **English**. Keep it that way also for
guides first drafted in Spanish.

## Index

| Guide | Covers | Status |
|---|---|---|
| [ENVIRONMENTS.md](ENVIRONMENTS.md) | DEV sandbox vs production vs local: Stacks, databases, ports, where the variables live, how a change is promoted | draft; databases and Stacks confirmed 2026-11-06 |
| [DEPLOY_KOMODO.md](DEPLOY_KOMODO.md) | The two Komodo Stacks, their Environment and repo; manual deploys; how to check whether `sgsync` runs; restart, rebuild, roll back; credentials | written 2026-11-10 from Komodo. **Warning**: production runs an older deploy than its Environment; read "Production is NOT running what its Environment says" before deploying it |
| [STORAGE_VOLUMES.md](STORAGE_VOLUMES.md) | How the studio storage reaches the API container, `library.root_path`, the volume health check; IT mounts the shares | written; health verified on both Stacks 2026-11-06 |
| [PERMISSIONS.md](PERMISSIONS.md) | The permission model (roles, ShotGrid vs manual memberships, global admins, project -> library pairs, per-user library exceptions, public / private libraries, the SHARE project, supervisors and curation, create checks, batch project links, admin "view as"), how a request is decided, the modes, every grant / revoke procedure by script and by SQL, the ShotGrid sync (service, API, direct), testing with your own account, diagnosis; plus the PostgreSQL and filesystem layers | written 2026-11-09; library exceptions, private libraries and SHARE checked on a local API, not yet on the sandbox; supervisor, curation, create checks, batch links and view as added 2026-11-11, checked on a local API |
| [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) | The 13 schemas (12 of the baseline + `audit`), the version / resource pattern, how the tables relate, where to read the detail | written |
| [MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md) | Writing, reviewing and applying a migration by hand on sandbox and production; migration log; production catch-up (`022`-`027` missing as of 2026-11-06) | written; **production catch-up pending** |
| [BACKUP_RESTORE.md](BACKUP_RESTORE.md) | Backups of the database, retention, restore drill | skeleton, parked 2026-11-06 |
| [DATA_MAINTENANCE.md](DATA_MAINTENANCE.md) | Deleting assets, orphaned data, test data cleanup, database size | draft |
| [RUNBOOK.md](RUNBOOK.md) | Symptom -> cause -> fix for the known failures, where the logs are; publish timeouts and the client's `ApiTimeoutError`, `503` from a missing migration, startup failures | draft; timeout and migration entries written from the code 2026-12-15 |
| [PUBLISH_LOG.md](PUBLISH_LOG.md) | The publish log `audit.publish_event` (migration `010`): who published what, when and into which versions, including refused and failed attempts; design, API integration, queries, retention | **implemented, not deployed** 2026-11-23: migration reported applied and backfilled on the sandbox (not re-checked, see MIGRATIONS_PROCEDURE.md); API, client and Asset Library History checked on a local cluster, not deployed |
| [PUBLISH_LOG_GUIDE.md](PUBLISH_LOG_GUIDE.md) | **How to use** the publish log: Asset Library History, SQL recipes, API, Python client, common questions (did it go through, where does this file come from, why no thumbnail), permissions, limits, troubleshooting | written 2026-11-23; SQL recipes run on the sandbox |
| [PUBLISH_FLOW.md](PUBLISH_FLOW.md) | What a publish does end to end from the operator's view: checks, the per-entity lock, versions, files, composition carry-forward, the publish log row, what each answer means, what the dry runs prove, the version status vocabulary, example script per kind | written 2026-12-15 from the code; open questions on kinds in use and on what the statuses mean to the studio |

Status words: **skeleton** = outline and open questions only; **draft** =
written from the code, not yet checked against the real hosts; **written** =
checked against the code and the existing documentation; **verified** = someone
followed it on the real environment.

## Conventions

- One guide per concern; a guide starts with "what this is about" and "when you
  need it", then the procedure. Reference tables go at the end.
- Commands are copy-pasteable and name the environment they are for. Never put
  real credentials or hostnames that are not already in the package README.
- Every procedure that writes to sandbox or production names who is allowed to
  run it and how to check the result.
- When a guide depends on a decision nobody has taken yet, keep an **Open
  questions** section at the top instead of guessing.
- Dates are absolute (`2026-11-04`), never "last week".

## Related

- `../../README.md` — architecture, environment variables, routes, authentication and authorization reference.
- `../../database_GunicornDocker/core_database/migrations/README.md` — migration files and their conventions.
- `../Architecture_api_database_and_client_database.md` — how the API and the Python client fit together.
- `../MULTI_SITE_STORAGE.md` — one database, one storage mirror per site (design).
- `../../test/README.md` — load tests and unit tests.
