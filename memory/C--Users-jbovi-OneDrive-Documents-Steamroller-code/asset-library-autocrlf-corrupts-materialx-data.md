---
name: asset-library-autocrlf-corrupts-materialx-data
description: "core.autocrlf=true + no binary attr corrupts web/vendor/materialx/JsMaterialXGenShader.data on branch switch → \"Could not find a nodedef\" in the official MaterialX view"
metadata:
  node_type: memory
  type: project
  originSessionId: ad52db09-b3f3-48f0-a3e8-bab9a583cd19
  modified: 2026-11-27T17:22:32.151Z
---

On this machine `core.autocrlf=true`, and asset_library's `.gitattributes` (as of 2026-11-27) does not mark `web/vendor/materialx/*` binary. Git treats `JsMaterialXGenShader.data` (Emscripten packed stdlib, read by byte offsets) as text, so any checkout/branch switch rewrites it with CRLF (+~28 KB) and the MaterialX stdlib loads corrupt: `[mtlx official] Could not find a nodedef for node '<x>_mat'` for every material, although the .mtlx files are fine.

Fix applied 2026-11-27 in 9.9.99_dev: restored bytes with `git cat-file blob HEAD:<path> > <path>` and added a LOCAL `.git/info/attributes` (`.../web/vendor/materialx/** binary`, `*.wasm binary`). Permanent fix (not yet done) = same lines in the repo's `.gitattributes` on main.

**Why:** the user lost time thinking materials or Vi's PIPELINE-2294 branch broke rendering; it was the line-ending conversion from switching branches.
**How to apply:** when the MaterialX view breaks after a checkout, compare `git hash-object --no-filters` against `git rev-parse HEAD:<file>` for the vendor files first. Also, /vendor/ is served `max-age=86400`, so a corrupt copy stays in QtWebEngine/browser cache: clear it (see [[asset-library-test-in-builtin-browser]]). Related: [[steamroller-sources-are-crlf]].
