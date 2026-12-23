---
name: repos-moved-to-d-drive
description: "Pipeline repos migrated C:→D: 2026-07-24; D: is now the live copy (client under 9.9.99_dev), C: copies are stale leftovers"
metadata: 
  node_type: memory
  type: project
  originSessionId: 067b9847-aacf-4666-97dd-1b938268587e
  modified: 2026-07-24T17:14:04.021Z
---

Desde 2026-07-24 la copia VIVA del pipeline está en `D:\steamroller_pipeline` (el usuario la migró desde C:). Layout D: `packages\steamroller\client_database\9.9.99_dev\{python,examples}`, `packages\steamroller\api_database\database_GunicornDocker\...`, librerías vendoreadas en `packages\libraries\<pkg>\<ver>\python` (requests 2.24.11, urllib3 1.26.8, chardet 3.1.9, certifi 2020.6.30, idna 3.1.6). Python del pipeline: `d:\steamroller_pipeline\packages\python\python\3.7\bin\python.exe`.

**Why:** las copias en C: (`client_database` sin carpeta de versión, `client_database - Copy`, urllib3 1.26.6/1.26.7) quedaron desactualizadas; durante la migración se perdió el fuente `asset_library_client.py` (recuperado del .pyc y reescrito — ver [[asset-library-tool]]).

**How to apply:** editar/leer siempre bajo D:, no C:. Ojo dos gotchas: (1) el `six` vendoreado en urllib3 ≤1.26.8 (six 1.12.0, solo `find_module`) NO funciona con Python 3.12 (`ModuleNotFoundError: urllib3.packages.six.moves`) — usar el Python 3.7 del pipeline o actualizar urllib3/six; (2) si un fuente falta pero hay `.pyc` en `__pycache__`, se puede reconstruir desensamblando con `marshal` + `dis`.
