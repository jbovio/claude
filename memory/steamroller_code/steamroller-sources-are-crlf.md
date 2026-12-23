---
name: steamroller-sources-are-crlf
description: The steamroller API / client / examples sources use CRLF line endings; multi-line perl/sed replacements silently miss, use the Edit tool or single-line sed
metadata:
  type: project
---

Every Python and SQL file under `D:\steamroller_pipeline\packages\steamroller\` (api_database, client_database, database_examples) is checked in with CRLF line endings.

**Why:** On 2026-10-13 several `perl -0pi` multi-line replacements on those files matched nothing because the patterns used `\n` while the files carry `\r\n`; single-line `sed -i` replacements worked (msys sed converts the endings transparently) and so does the Edit tool.

**How to apply:** For edits spanning several lines use the Edit tool (Read first); keep `sed -i` to one-line substitutions. After a Bash edit, check `grep -c $'\r' file` equals the line count so the diff stays clean. New files written with the Write tool come out LF-only, which git handles.
