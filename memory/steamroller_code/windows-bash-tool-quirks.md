---
name: windows-bash-tool-quirks
description: "Bash-tool and auth gotchas on this Windows box — long quoted heredocs fail, bare python is the Store stub, sandbox API needs API_AUTH_ENABLED=1 outside rez"
metadata:
  node_type: memory
  type: project
  originSessionId: f4e49df7-6552-4935-99f8-2bb74195f122
  modified: 2026-11-02T17:54:57.619Z
---

- Long quoted heredocs (`cat > f <<'EOF' ... EOF`, ~100+ lines) fail in the Bash tool here with
  "unexpected EOF while looking for matching `'`" even though the content is fine. Write the
  script with the Write tool (scratchpad) and run it with Bash instead. Short heredocs work.
- `python` on PATH is the Microsoft Store stub ("Python was not found"). Use
  `/c/Libraries/python/Python312/python.exe` (or `py`) in Bash.
- The DEV sandbox API (`http://10.100.0.43:82`) enforces SRA auth since 2026-11: outside
  `rez env` export `API_AUTH_ENABLED=1` (rez's client_database package.py sets it) and
  `API_AUTH_INTERACTIVE=0` so a stale token raises instead of opening the login dialog.
  The cached token is `D:\steamroller_pipeline\auth\token.txt`; never print it.
- `MSYS_NO_PATHCONV=1` is needed when passing `D:\...` style args is not enough:
  Git Bash rewrites `/d/...` paths given to native Windows exes into `C:\d\...` in some
  cases; pass Windows-style paths (`D:\...`) to python.exe.

**Why:** cost me several retries in the 2026-11-02 session (wipe_examples.py + lv_assets
migration).

**How to apply:** for any multi-line script, Write it to the scratchpad first; set the two
API_AUTH vars before running examples against the sandbox. Related:
[[steamroller-local-db-test-harness]].
