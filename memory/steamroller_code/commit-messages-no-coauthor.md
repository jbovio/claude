---
name: commit-messages-no-coauthor
description: Leave the Claude Co-Authored-By line out of commit messages for this user
metadata:
  node_type: memory
  type: feedback
  originSessionId: 0af11c31-f885-402c-b713-070adddad875
  modified: 2026-12-16T20:29:40.454Z
---

When writing or proposing commit messages, leave out the `Co-Authored-By: Claude ...` line.

**Why:** the office officially uses Copilot, so the user does not want Claude credited in commits (said 2026-12-16; it is not about the quality of the work).
**How to apply:** give commit messages without the trailer; same style as before (conventional `feat(scope): ...`, short bullet body).
