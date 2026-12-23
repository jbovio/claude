---
name: database-examples-package
description: New rez package database_examples holds all API example scripts (moved out of client_database); namespace merged via pkgutil.extend_path
metadata: 
  node_type: memory
  type: project
  originSessionId: f6c5b212-bcd1-4892-888f-d578a99c3d93
  modified: 2026-08-06T15:00:19.018Z
---

Nuevo paquete rez `D:\steamroller_pipeline\packages\steamroller\database_examples\9.9.99_dev` (2026-08-06): el usuario movió ahí la carpeta `steamroller/tools/examples` que vivía en client_database. client_database ya NO trae examples — solo `steamroller/tools/client`.

Arreglos aplicados para que funcione:
- `package.py`: faltaba coma tras `'client_database'` en requires (concatenaba a `'client_databasepython'`); ahora requires = general_utils, client_database, python. `PYTHONPATH.prepend` (no append) como asset_library.
- `examples/__init__.py` era una copia del `__init__` del paquete client (importaba `.http`, `.asset_client`... inexistentes); reemplazado por docstring vacío.
- `steamroller/__init__.py` y `steamroller/tools/__init__.py` del nuevo paquete Y de client_database ahora usan `pkgutil.extend_path` para coser el namespace compartido en cualquier orden de PYTHONPATH (patrón tomado de asset_library).

Los ~72 scripts de ejemplo usan un bloque estándar de 4 líneas que importa `examples/_bootstrap.py`: fuera de Rez agrega el python/ propio, el de client_database y las librerías vendoreadas (packages/libraries) a sys.path, calculado desde `__file__` (los viejos `sys.path.insert("../../python")` solo funcionaban con el layout de client_database, donde examples/ está junto a python/ — en client_database sigue existiendo esa copia vieja de examples). health_check.py ya no hardcodea el asset type 'character': hace round-trip con el primer tipo que exista.

Verificado con el python 3.7 de rez: ambos paquetes importan juntos en ambos órdenes; compileall sin errores. `steamroller.core` no existe en ningún repo — el try/except de los `__init__` siempre cae al pass (y el requires `'steamroller.core'` de asset_library probablemente no resuelva).

OJO rez pisa API_BASE_URL: el commands() de client_database hace env.API_BASE_URL.set(...), así que dentro de un rez env el valor del shell se ignora. 2026-08-06 se cambió el default de http://10.100.0.43:81 (servidor remoto con backend caído → 502) a http://localhost:81 (Docker local del user). Verificado `rez-env database_examples -- python health_check.py` → 10/10. CLI de rez: D:\steamroller_pipeline\rez\3.1.1\Scripts\rez\rez-env.exe; REZ_CONFIG_FILE apunta a config\3.1.1\rezconfig.py; release_packages_path = packages\steamroller (la carpeta de versión 9.9.99_dev es la versión que rez ve). El user bajó version a '1.0.0' en package.py de database_examples.

Relacionado: [[project-architecture]], [[repos-moved-to-d-drive]], [[asset-library-tool]]
