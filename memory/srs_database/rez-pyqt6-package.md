---
name: rez-pyqt6-package
description: Paquete Rez PyQt6 6.4.2 (con QtWebEngine) para python-3.7 en D:\steamroller_pipeline\packages\libraries\PyQt6; límites de versión cp37 y cómo se instaló
metadata: 
  node_type: memory
  type: project
  originSessionId: ced70b64-ec33-4ac1-8933-a4ea842410b2
  modified: 2026-08-17T19:04:18.873Z
---

Paquete Rez `PyQt6-6.4.2` creado 2026-08-17 en `D:\steamroller_pipeline\packages\libraries\PyQt6\6.4.2\` (payload pip en `python/`, convención igual al paquete `PyQt` 5.16.13). `package.py`: requires `python-3.7`, añade `{root}/python` a PYTHONPATH y `{root}/python/bin` a PATH.

Límites de compatibilidad con Python 3.7 (verificados en PyPI):
- PyQt6 publica wheels cp37-abi3 hasta **6.6.0**, pero 6.5.3/6.6.0 exigen `PyQt6-sip >=13.6` que ya no tiene wheel cp37 → el tope real instalable es **PyQt6 6.4.2**.
- Stack instalado (pineado): PyQt6==6.4.2, PyQt6-sip==13.5.2, PyQt6-Qt6==6.4.3, PyQt6-WebEngine==6.4.0, PyQt6-WebEngine-Qt6==6.4.3.
- **Incluye QtWebEngine** (el PyQt5 del pipeline no lo trae — relevante para [[srs-database-project-overview]] y el modo standalone de asset_library, que embebe la UI si hay binding con QtWebEngine).

Cómo instalar/actualizar: el python rez está en `D:\steamroller_pipeline\packages\python\python\3.7\bin\python.exe` (ojo: el exe está bajo `bin\`). Hay que correr pip con `-E -s` porque el PYTHONPATH del entorno mete el pip de rez 3.1.1 (incompatible con 3.7, ImportError Literal):
`python.exe -E -s -m pip install --target <pkg>\python <pins>`

Verificado: `rez env PyQt6 -- python -c "from PyQt6.QtWebEngineWidgets import QWebEngineView"` → Qt 6.4.2, OK.
