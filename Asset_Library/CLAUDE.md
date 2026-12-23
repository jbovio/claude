# Asset_Library — context archive

Snapshot (2026-12-23) of the Claude context accumulated while building the Steamroller
asset database (api_database / client_database) and the asset_library web UI.
It is a **copy**: the live code and docs stay in `D:\steamroller_pipeline\packages\steamroller\`.
If something here disagrees with the live repo, the repo wins.

## Layout

- `CLAUDE_md/steamroller_packages_CLAUDE.md` — main project guide (copy of
  `D:\steamroller_pipeline\packages\steamroller\CLAUDE.md`). Read this first.
- `CLAUDE_md/Steamroller_code_CLAUDE.md` — guide for `OneDrive\Documents\Steamroller_code`.
- Memory lives at the repo root, `../memory/<project>/` (see `../README.md`). For this project:
  - `C--Users-jbovi-OneDrive-Documents-Steamroller-code` — newest (Aug–Dec 2026): workflow rules, test harness, Nextcloud, assemblies scope.
  - `C--Users-jbovi-Documents-jbovio-claude-SRS-database` — SRS database overview, schema/migrations, shot/sequence tracks, USD tools.
  - `C--Users-jbovi-Documents-jbovio-claude` — oldest (Jun–Aug 2026): design history of each branch (look, light, rig, motion, assemblies...).
  Each folder has a `MEMORY.md` index. Older entries may be stale (e.g. "pending migration").
- `docs/` — copies of the official docs:
  - `api_database/` (from `api_database/docs`, incl. `ops/` guides)
  - `asset_library/` (from `asset_library/9.9.99_dev/docs`)
  - `client_database/` (from `client_database/9.9.99_dev/docs`)

## Updating

Run `..\sync.ps1` from the repo root. `sync_context.ps1` here only refreshes
`docs/` and `CLAUDE_md/` (sources listed in its `$Mirrors` / `$Files`).

The repo uses the **personal** git identity (jbovio001@gmail.com, personal GitHub).
Work code repos keep the office git; never mix them.

## Key working rules (from memory)

- Never run migrations/Docker against the real DB: hand the user the SQL/commands.
- psql SQL for the user: one-line, no `--` comments.
- Commit messages without the Claude Co-Authored-By line.
- Steamroller sources are CRLF; official docs are in English.
- Asset DB never uses Blue Sky; legacy Qt asset library is obsolete.
