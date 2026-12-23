---
name: claude-context-archive-personal-git
description: Claude context archive at Documents\cloude\Asset_Library goes to personal GitHub; work repos stay on office git
metadata:
  node_type: memory
  type: project
  originSessionId: ac5e67f2-e8cc-44fd-a144-e54189605394
  modified: 2026-12-23T16:12:11.107Z
---

Claude context (memory, CLAUDE.md copies, docs) is archived at `C:\Users\jbovi\Documents\cloude\Asset_Library`, a git repo pinned locally to the personal identity `jbovio <jbovio001@gmail.com>`, meant for a personal GitHub repo (no remote set yet as of 2026-12-23). `sync_context.ps1` there refreshes it (`-Commit`, `-Push`).

**Why:** the office doesn't use Claude, so Claude config/context lives on the user's personal GitHub; work code repos (D:\steamroller_pipeline etc.) keep the office git/Azure DevOps setup.

**How to apply:** never push Claude config into work repos or work code into the personal repo. When adding a new memory folder or doc source, add it to `$Mirrors` in `sync_context.ps1`. See [[git-identity-personal-vs-work]].
