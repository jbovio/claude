---
name: git-identity-personal-vs-work
description: "Remnants of War must use the personal GitHub identity, never the Steamroller work Git setup"
metadata:
  node_type: memory
  type: feedback
  originSessionId: cec15c0b-c482-403e-a1b4-1d5d45dcbda4
  modified: 2026-12-22T17:42:11.708Z
---

Remnants of War commits must be authored as `jbovio <jbovio001@gmail.com>` and go to `https://github.com/jbovio/RemnantsOfWar.git`. Juan also has a work setup (Steamroller: `D:/steamroller/...`, Azure DevOps credentials in system git config) that must never be mixed in.

**Why:** Juan explicitly warned on 2026-12-22 not to confuse this personal project with the Steamroller work Git.

**How to apply:** Before any commit/push, check `git config user.email` and `git remote -v` in the repo. Identity is pinned in the repo's local git config (set 2026-12-22), so a global change for work won't leak in. Never push to or pull from a Steamroller/Azure DevOps remote from this repo.
