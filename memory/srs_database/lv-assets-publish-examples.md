---
name: lv-assets-publish-examples
description: Trabajo en curso — ejemplos de publicación LV_assets (assets olivia/dojo) replicando el patrón cube/rock; oliviaHightops ya hecho y validado
metadata: 
  node_type: memory
  type: project
  originSessionId: bbde0711-1d30-486a-91bd-cd80e7b92c8d
  modified: 2026-08-11T18:29:58.095Z
---

Trabajo en curso (empezado 2026-08-06): replicar los ~25 assets de modelo de
`D:\Steamroller\internal\USD\projectRoot\assets` (bench, dojo, olivia*, locker, etc.)
como ejemplos de publicación estilo replicate_cube/rock_publishes.

- Scripts: `D:\steamroller_pipeline\packages\steamroller\database_examples\9.9.99_dev\python\steamroller\tools\examples\LV_assets\<asset>\` (NNN_*.py + run_all.py + README.md en LV_assets). Como están 2 niveles bajo examples/, el sys.path insert añade `..\..` para encontrar `_bootstrap`.
- Referencia para los scripts: `replicate_cube_publishes` (NO rock). Diferencias clave pedidas por el usuario (2026-08-06 y 2026-08-10): las versiones de los recursos variant/model salen de AssetSummary (`next_variant_version`, `next_model_versions(V).get('model')`), nada de TEMP_VERSION hardcodeado; rutas de recursos con prefijo `{LIBRARY_ROOT}/assets/{asset}/...` donde `LIBRARY_ROOT = library_client.get_by_id(library_id).root_path` (antes era LIBRARY_NAME — el usuario pidió usar el root_path de la librería; pipeline → "Nextcloud/pipeline"). Global `LOCAL_DRIVE = "D:/"` definido antes de USER_ID (aún sin uso en rutas). PROJECT_ID default = 9.
- USD estilo BD: `C:\Users\jbovi\Documents\SRS\LV_assets\<asset>\` siguiendo la estructura de `C:\Users\jbovi\OneDrive\Documents\Steamroller_code\database_files\cube` (model/hero/v001/payload.usd + lods/lod0.usd, looks/default/<rep>/materials|textures/v001), conservando el prim raíz del asset (`/oliviaHightops`). Convenciones confirmadas por el usuario (2026-08-06):
  - Nombres de variantSet = los del cube: `representation` (model y look, con variante `standin` en el look), `modelLod`, `looks`. NO usar los nombres del fuente (modelRepresentation/lookVariant/lookRepresentation).
  - El usd raíz del variant se escribe como `database_files\cube2\default\cube_default_v008.usd`: assetInfo con dict `requires` (rutas a looks/model/materials/textures), `prepend inherits` a clases `_class_<asset>` / `_class_<asset>_<variant>`, kind=component, payload list, extentsHint, defs de las clases vacías al final. Sin customLayerData tipo "Master ... file".
  - Los *_mtl se exportan SIN los `doc = ...` gigantes de Autodesk (script scratchpad con regex; 21KB→3.7KB) y con la ruta de texturas reescrita (`../../../textures/versions/v001/lod0/` → `../../textures/v001/`).
  - Hay pxr (`py -c "from pxr import Usd"`) para validar composición del stage.
- ESTADO 2026-08-06: los 24 assets están generados y validados con dry-run contra el API local (falta el publish real). `dojo` se saltó: es assembly (patrón singleAssembly, no publish_models). Los generadores `gen_assets.py` (jerarquía USD, escanea el fuente) y `gen_scripts.py` (scripts con datos bakeados) quedaron en el scratchpad de la sesión bbde0711; el README de LV_assets tiene la tabla completa con particularidades por asset.
- Particularidades del fuente descubiertas: dojoMat/heavyBag/wingShunFummi/garment04 tienen la geo inline en el wrapper (el generador copia el wrapper remapeando rutas); bench-hero y ceilingLight están vacíos también en el fuente; olivia/oliviaPants/oliviaShirt usan payload target `<prim>/model/geo` a nivel lod (targets se extraen por nivel del wrapper fuente); oliviaHoodie referenciaba texturas de oliviaShorts (reescrito a local); oliviaShirt tiene 6 looks y hero con lod0/lod1/lod2; hangingGarment 5 variants, pictureFrame 2.
- API local responde en `http://localhost:81` (nginx), no en :80. LIBRARY default: `pipeline` (id 6).
- ESTADO 2026-08-11: assemblies publicados en `lv_assemblies/`: hangerSet (default v002 6 items, variantA v001 2 items — v001 parcial borrado) y dojo (default v001 y trash v001, 38 items c/u, con hangerSet como assembly ANIDADO ×3 — requirió migración 009, ver [[srs-db-schema-and-migrations]]). Los layouts USD de dojo pinean hangerSet con `asset="hangerSet"` en customData (el exporter no distingue sets) — el service hace fallback asset→assembly por nombre. Los scripts NO son idempotentes: cada corrida publica una versión nueva — no re-correr "para verificar".
- Trampa publish parcial: `publish_assembly` crea el assembly_variant_version ANTES de resolver los items y sin transacción — un item inválido deja una versión "published" incompleta que hay que borrar a mano (resource.assembly_variant_resource primero, luego version.assembly_variant_version; items cascadean). Pasó con dojo default/trash v001, hangerSet default v001 y singleAssembly/default v3 (todos limpiados 2026-08-11; singleAssembly/default quedó con hueco v1,v2,v4 — el próximo publish será v5).
- Trampa dry-run: en asset nuevo, `asset.variant(...)` devuelve None antes del primer publish real — los pasos 002/003 llevan guard para model/look_compatibility=None.

Relacionado: [[srs-database-project-overview]], [[srs-client-database-library]]
