---
name: pyqt6-webengine-package
description: New PyQt6 rez package for asset_library standalone QWebEngine; pinned to Qt 6.5.2 by the Python 3.7.9 ceiling
metadata: 
  node_type: memory
  type: project
  originSessionId: f9dc3102-cb8c-4728-90a2-2501295b5f20
---

New rez package `PyQt6` (version `6.0.0`, internal versioning) at
`packages/libraries/PyQt6/6.0.0/` to give asset_library standalone an embedded
QtWebEngine (`QWebEngineView`). Created 2026-06-30.

Key constraints discovered:
- The tool **runtime** under `rez env asset_library` is **Python 3.7.9** (rez
  package `python`, only 3.7 exists). The `rez\3.1.1\Scripts\python.exe` 3.10.13
  only runs the rez CLI, NOT the tool runtime.
- PyQt6 ≥6.6.0 needs `PyQt6-sip ≥13.6` which has no cp37 wheel → impossible on 3.7.
  Newest coherent set on 3.7.9 = **PyQt6 6.5.2 / Qt 6.5.2** (PyQt6==6.5.2,
  PyQt6-Qt6==6.5.2, PyQt6-WebEngine==6.5.0, PyQt6-WebEngine-Qt6==6.5.2,
  PyQt6-sip==13.5.2). MUST pin PyQt6-Qt6/WebEngine-Qt6 — they have no Python tag so
  pip otherwise grabs Qt 6.11 → ABI crash against the 6.5 bindings.
- Truly-newest PyQt6 (6.11) would require bumping the `python` rez package to ≥3.8
  (ideally 3.10). User chose to stay on 3.7.9 for now.
- **Qt.py 1.4.4 does NOT support PyQt6** (only PySide/2/6, PyQt4/5). So
  stage_standalone.py imports PyQt6 directly (PyQt6-first, Qt.py/PyQt5 fallback for
  DCCs), with scoped-enum and exec() shims. PySide6 was the alternative (Qt.py-
  supported, bundles WebEngine) but user picked PyQt6.

Vendoring: `pip download` the pinned set with `--python-version 37 --platform
win_amd64 --only-binary=:all: --no-deps`, then unzip each .whl into the package's
`python/` folder. Smoke-test with the 3.7.9 interpreter (sip is cp37, not abi3).

Related: [[asset_library_tool]]
