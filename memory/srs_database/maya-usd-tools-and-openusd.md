---
name: maya-usd-tools-and-openusd
description: Paquete maya_usd (import/export/utils/simple_ui para stages USD en Maya) y el paquete rez openusd (pxr standalone) — con la regla de nunca mezclar openusd con entornos que lancen Maya
metadata: 
  node_type: memory
  type: project
  originSessionId: 6a1e4719-9406-4192-b40f-9b23a8a2859a
  modified: 2026-08-14T16:10:51.705Z
---

Paquete `maya_usd` (D:\steamroller_pipeline\packages\steamroller\maya_usd\9.9.99_dev\python\steamroller\tools\maya_usd\), construido 2026-08-10:

- `import.py` (nombre = keyword: cargar con `importlib.import_module("steamroller.tools.maya_usd.import")`): `import_usd(path, data, as_payload=False)` referencia el USD bajo un prim raíz `{asset}_{variant}_{NNN}` en el stage activo, estampa metadata `data` (asset/library/variant/variant_version/element*) — con fallback a customData['data'] si el campo `data` no está registrado — y translate (0,0,0). `get_active_stage()` resuelve el stage vía `outStageCacheId` + `UsdUtils.StageCache` (mayaUsd.ufe.getStage devolvía instancias recompuestas sin las ediciones no guardadas → números de elemento repetidos).
- `export.py`: `export_stage(output_path, lookset=None, assembly_name=None)` escribe el assembly estilo singleAssembly_default_v001.usd (raíz Xform + variantSet `lookset` con overs `variants={string looks=...}` por instancia; referencias relativas al archivo; usda texto autorado directo en un layer en la ruta destino para evitar warnings de resolución). Pregunta el lookset con promptDialog si no se pasa.
- `utils.py`: `items_from_file(path)` / `items_from_stage(stage=None)` → items para `PublishClient.publish_assembly` (identidad desde metadata `data` con fallback a parsear `{asset}_{variant}_vNNN` del filename; transform de xformOps; lookset expandiendo cada variante del variantSet `lookset`). REGLA del API: cada selección de lookset DEBE llevar `look` — representation sola se descarta y el item va con lookset None (los assets LV como hangerWide/hangingGarment solo tienen variantSet `representation`, sin looks).
- `simple_ui.py`: diálogo Qt (PySide6/2) con 4 tabs — Assets (library→asset/assembly→variant→version), Sequences y Shots (project→entidad→variant→track previs/layout/camera/light o receta→version; SequenceClient espeja a ShotClient), y Export (tipo asset/assembly/shot/sequence/camera/previs → export_stage o export_asset/export_previs). Botones compartidos Import + Replace Selection (selección UFE vía `cmds.ls(ufeObjects=True)`, confirma, captura xformOps, borra, reimporta con mismo nombre, rollback si falla). data metadata incluye asset_id/variant_version_id. Al recargar en Maya SIEMPRE recargar también el módulo import (`importlib.reload(import_module(...))`) — módulo cacheado causó pérdida de un prim en un replace.
- `import_usd` tolera archivos sin defaultPrim (previs exportados crudos): referencia el primer prim raíz con warning. `export_previs`/`export_camera`/`export_asset` usan `_maya_usd_export` (mayaUSDExport + garantía de defaultPrim).
- Ejemplo consumidor: database_examples .../examples/lv_assemblies/hangerSet/001_publish_assembly.py (ITEMS = items_from_file del layout en D:\Nextcloud\Pipeline\assets\hangerSet\default\).

Paquete rez `openusd` (D:\steamroller_pipeline\packages\libraries\openusd\24.11\): wheel usd-core 24.11 cp37 vendoreado (el python rez del pipeline es 3.7; usd-core 25.x ya no tiene wheel 3.7). `requires=['python-3.7']`.

REGLA CRÍTICA: nunca poner `openusd` en requires de paquetes que lancen Maya (database_examples arrastra maya-2026/maya_usd) — su pxr cp37 tapa al pxr de mayaUsd dentro de Maya y da `DLL load failed while importing _tf`. Se pide explícito solo para Python fuera de Maya: `rez env database_examples openusd -- python <script>.py`. Ya se intentó y se revirtió (2026-08-10).

Relacionado: [[srs-client-database-library]], [[lv-assets-publish-examples]], [[srs-database-project-overview]]
