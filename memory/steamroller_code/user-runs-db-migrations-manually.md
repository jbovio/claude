---
name: user-runs-db-migrations-manually
description: "For the Steamroller asset database, write migration SQL but never execute it against the real DB; the user applies migrations by hand"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 3584d697-a2ea-4171-8dd3-50e17042497e
  modified: 2026-09-30T14:32:59.631Z
---

For the Steamroller asset database (`D:\steamroller_pipeline\packages\steamroller\api_database`), write the migration SQL and hand it over; never run it (or anything that writes) against the real database at 10.100.0.43. The user applies migrations manually in psql / pgAdmin.

**Why:** The user said so explicitly when approving the material / texture-set plan on 2026-09-29 ("la migracion la ejecuto yo manualmente en la base de datos").

**How to apply:** Deliver migrations as idempotent, ASCII-only numbered files in `core_database/migrations/`, with a read-only precheck and a rollback next to them in a `_`-prefixed folder (the runner ignores those). `run_migrations.py` re-applies every `NNN_*.sql` each run, so a step that must wait for a deploy cannot sit in the numbered chain. To verify, use the throwaway cluster described in [[steamroller-local-db-test-harness]].
