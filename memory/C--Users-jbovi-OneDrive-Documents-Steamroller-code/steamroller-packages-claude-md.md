---
name: steamroller-packages-claude-md
description: "Where the asset-database code lives (D: rez packages, not the cwd) and the CLAUDE.md that documents it"
metadata:
  node_type: memory
  type: reference
  originSessionId: fdbb772c-c42d-4b93-add2-149bde8a8228
  modified: 2026-10-07T19:21:35.227Z
---

The asset-database code is NOT under the session cwd (`Steamroller_code`): it lives in
rez packages at `D:\steamroller_pipeline\packages\steamroller\` (`api_database`,
`client_database/9.9.99_dev`, `database_examples/9.9.99_dev`, `asset_library/9.9.99_dev`;
each its own git repo). A project guide written on 2026-10-07 is at
`D:\steamroller_pipeline\packages\steamroller\CLAUDE.md` (URLs for sandbox/production/local,
API_BASE_URL precedence, client API cheat sheet, example-script conventions);
`Steamroller_code\CLAUDE.md` imports it. Read it when it is not already in context.

Related: [[steamroller-local-db-test-harness]], [[user-runs-db-migrations-manually]].
