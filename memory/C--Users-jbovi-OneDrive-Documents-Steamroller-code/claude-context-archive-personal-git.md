---
name: claude-context-archive-personal-git
description: "Claude context archive repo \"claude\" at Documents\\cloude goes to personal GitHub; work repos stay on office git"
metadata:
  node_type: memory
  type: project
  originSessionId: ac5e67f2-e8cc-44fd-a144-e54189605394
  modified: 2026-12-23T16:18:21.377Z
---

Claude context is archived in the git repo `C:\Users\jbovi\Documents\cloude` (to be pushed as repo "claude" on the user's personal GitHub; no remote yet as of 2026-12-23), pinned locally to `jbovio <jbovio001@gmail.com>`. `sync.ps1` at the root mirrors every `~/.claude/projects/*/memory` into `memory/<project>/` automatically and runs each `*/sync_context.ps1` (Asset_Library one copies docs + CLAUDE.md from D:\steamroller_pipeline); `-Commit`, `-Push`.

**Why:** the office doesn't use Claude, so Claude config/context lives on the user's personal GitHub; work code repos (D:\steamroller_pipeline etc.) keep the office git/Azure DevOps setup.

**How to apply:** never push Claude config into work repos or work code into the personal repo. New doc sources for a topic go in that folder's `sync_context.ps1`; new memory projects are picked up on their own. See [[git-identity-personal-vs-work]].
