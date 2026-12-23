---
name: psql-paste-one-line-sql
description: "User pastes SQL into psql as a single line, so -- comments swallow the rest (incl. COMMIT); give comment-free one-liners"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 1af5ba9b-27f8-40a6-8aae-50962bc6ce45
  modified: 2026-11-24T21:43:28.215Z
---

When the user runs SQL I write, they paste it into psql (pgAdmin's psql.exe) and it arrives as ONE line. Any `--` comment then comments out everything after it, including the check SELECT and the `COMMIT`, leaving the transaction open (`asset_sandbox=*>`).

**Why:** happened twice on 2026-11-24 (testScarabA GLB registration); the inserts sat uncommitted until they typed COMMIT.

**How to apply:** for SQL the user will run, give a comment-free one-line version (BEGIN; ...; COMMIT;) in the chat, ready to paste; keep explanations outside the SQL. If a file has comments, tell them to use `\i 'path'` instead of pasting. Related: [[user-runs-db-migrations-manually]].
