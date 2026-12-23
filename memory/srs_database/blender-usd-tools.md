---
name: blender-usd-tools
description: "blender_usd — bake de referencias USD a collections + instancias Empty, usd_import/usd_export espejo de maya_usd, verificado headless en Blender 5.0 (la versión en uso) y 4.5"
metadata: 
  node_type: memory
  type: project
  originSessionId: e41c5847-dccb-4b3e-8769-9e2b8b6001ff
  modified: 2026-08-17T18:00:32.848Z
---

Paquete `D:\steamroller_pipeline\packages\steamroller\blender_usd\9.9.99_dev\` (creado 2026-08-17). Espejo de [[maya-usd-tools-and-openusd]] pero sin stage vivo: Blender bakea la composición al importar, así que el "stage" es una collection.

**Diseño**: collection `usd_stage` (marker `srs_stage`) = stage; collection oculta `usd_libraries` (excluida del view layer) con UN bake por archivo USD (dedup por prop `srs_source`); cada elemento = Empty con `instance_type='COLLECTION'` + custom prop `srs_data` (asset/library/variant/variant_version/usd_path/is_payload/ids) — equivalente al metadata `data` de maya_usd. Look por elemento: props `srs_look` / `srs_representation`.

**Módulos** (`python/steamroller/tools/blender_usd/`): `usd_import.py` (import_usd, get_stage_collection — nombres sin keyword, no hace falta el hack importlib de maya) y `usd_export.py` (export_asset/camera/previs vía wm.usd_export + fixup defaultPrim; export_stage reconstruye el assembly con REFERENCIAS al archivo original, no la geo bakeada — misma estructura que maya export_stage, lookset variantSet incluido).

**Blender en uso: 5.0** (5.0.1, pxr/USD 25.08 bundled); también instalado 4.5.3 LTS (USD 25.02). Smoke test pasa idéntico en ambos.

**Conversión de espacios (verificada empíricamente en 5.0 y 4.5)**: el importer pone +90°X y escala=metersPerUnit en el root del bake (Y-up cm → Z-up m). El export aplica la inversa: matriz rebasada con Rx(-90) (cambio de base Z-up→Y-up) y translate dividido entre metersPerUnit del asset fuente; upAxis/mPU del assembly se copian del primer asset referenciado. Test: (1,2,3) m Blender → (100, 300, -200) en assembly Y-up cm. ✓

**Verificado**: Blender 4.5 trae pxr bundled (USD 25.02) — no necesita el paquete openusd. `data` metadata cae a customData['data'] (el pxr de Blender no registra el campo); utils de maya ya leen ambos. Smoke test headless en scratchpad (`test_blender_usd.py`): import x2 con dedup, numeración 001/002, export_stage con referencias componiendo, export_asset con defaultPrim.

**Pendiente**: rez package `blender` no existe aún en packages/software (package.py lo requiere); utils.py estilo maya (items_from_stage para publish — items_from_file de maya_usd ya sirve tal cual fuera de Maya); UI; captura de looks reales al importar (el bake pierde los variants).
