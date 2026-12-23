---
name: asset-library-test-in-builtin-browser
description: "How to run the real asset_library UI against the sandbox API in the built-in browser, and the Maya QtWebEngine cache gotcha"
metadata:
  node_type: memory
  type: reference
  originSessionId: 1af5ba9b-27f8-40a6-8aae-50962bc6ce45
  modified: 2026-11-24T21:43:34.523Z
---

- Real UI without a DCC: a small script that puts `asset_library/9.9.99_dev/python` and `client_database/9.9.99_dev/python` on sys.path, FORCES `os.environ["API_BASE_URL"]="http://10.100.0.43:82"` (this machine has `API_BASE_URL=http://localhost:81` set globally, so setdefault is not enough), sets `API_AUTH_ENABLED=1`, `API_AUTH_INTERACTIVE=0`, subclasses `bridge_core.DCCAdapter` (host, html_path = web/asset-library.html, api_base, stub op_reference/op_import/scene_name) and calls `bridge_core.serve()`. It takes the first free port in 8137-8147 (Maya's bridge is usually on 8137). Open it with the built-in browser's preview_start; the token comes from the cached SRA token.
- Maya's bridge can be inspected directly: `curl http://127.0.0.1:8137/ping`, `/js/<file>` shows exactly which JS Maya is served.
- Gotcha found 2026-11-24: the bridge served `js/` with `Cache-Control: max-age=86400`, so Maya's QtWebEngine kept a stale `mtlx_view.js` across `stage_maya.shutdown()/launch()`. Fixed in bridge_core.py (js/ → no-cache, vendor/ keeps max-age). One-off cure for an already-stale cache: `QWebEngineProfile.defaultProfile().clearHttpCache()` (PySide6.QtWebEngineCore) between shutdown and launch.

Related: [[steamroller-local-db-test-harness]], [[windows-bash-tool-quirks]].
