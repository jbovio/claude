---
name: asset-db-ops-docs-english
description: Asset-database documentation is written in English; operations guides live in api_database/docs/ops/ with a status per guide and open questions at the top
metadata:
  node_type: memory
  type: feedback
  originSessionId: 95455804-d06c-419b-bf48-500978fd3f19
  modified: 2026-11-06T19:36:41.469Z
---

The official language of all asset-database documentation is **English** (decided 2026-11-06),
even though the user writes in Spanish. Operations guides (environments, Komodo deploy,
storage volumes, permissions, migrations procedure, backups, data maintenance, runbook,
publish flow) live in `api_database/docs/ops/`, indexed by its `README.md` with a status
word per guide (skeleton / draft / written / verified). Design docs stay in `docs/`.

**Why:** the existing docs mixed Spanish and English; the user wants a single official
language, and operational docs separated from design docs so whoever is on duty finds them.

**How to apply:** write new guides in English, in `docs/ops/`, update the index status row;
when something depends on information only the user has (Komodo setup, backup policy,
which migrations are applied), put an "Open questions" section at the top instead of
guessing. Related: [[steamroller-packages-claude-md]], [[user-runs-db-migrations-manually]].
