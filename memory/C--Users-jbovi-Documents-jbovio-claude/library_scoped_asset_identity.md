---
name: library-scoped-asset-identity
description: "Asset identity = (library, name) — IMPLEMENTED 2026-07-14 (migración 002 + baseline + server + cliente + ejemplos); pendiente user aplicar migración + rebuild"
metadata: 
  node_type: memory
  type: project
  originSessionId: c6e3d1b0-591c-4a21-81b5-a6ae19795808
---

IMPLEMENTADO 2026-07-14 (mismo día que se decidió la spec): la identidad de un asset es **(librería + nombre)**. Pendiente del usuario: aplicar migración 002 (o recreate desde baseline) + rebuild Docker + republish.

Implementación:
- `002_library_scoped_identity.sql` con pre-checks (aborta con mensaje claro si hay NULLs o duplicados); baseline 001 actualizado igual. FK library ahora ON DELETE RESTRICT. `create_asset_with_project()` ganó `p_library_id` (2º parámetro).
- Repos: `get_by_library_and_name(library_id, name)` + `resolve_in_library(library_id, ref)` en asset/assembly (ref numérico → por id, valida pertenencia a la librería); `LibraryRepository.resolve_ref(ref)`. `variant_summary_repo.get_variant_summary(asset_id, ...)` y `representation_tree_repo.get_tree_by_asset_id(asset_id)` ahora reciben id (la ruta resuelve).
- Rutas: helper compartido `app/routes/_lookup.py` (resolve_library / resolve_library_asset / resolve_library_assembly → (row, err_404)). Nuevas: `/libraries/<library>/assets/<asset>`, `.../representation-tree`, `/summary/<library>/<asset>/<variant>`, `/libraries/<library>/assemblies/<assembly>`. POST /assets y /assemblies devuelven 400 sin library_id.
- publish_service: `_resolve_asset`/`_find_asset`/`_resolve_assembly` exigen library_id para lookup por nombre; mismatch de librería en asset/assembly existente ahora RECHAZA (antes movía silenciosamente). publish_textures + validate_* ganaron `library_id`. Assembly items se resuelven en la librería del assembly (`_resolve_assembly_item(spec, library_id)`). `_EXPANDED_SELECT` de items incluye `asset_library_id`.
- Cliente: `AssetSummary(name, library)` / `AssemblySummary(name, library)` (posicionales obligatorios, nombre o id); `get_asset_by_name(name, library)`, `get_representation_tree(name, library)`, `SummaryClient.get_variant_summary(asset, library, variant)`, `AssemblyClient.get_by_name(name, library)`. `AssemblyItemView.asset()` resuelve por (asset_id, asset_library_id).
- 39 ejemplos + docs actualizados (patrón `LIBRARY = os.environ.get("LIBRARY", "steamroller")`); paths de publish ahora `/assets/{LIBRARY_NAME}/{asset}/{variant}/...` (incl. generate_mockup_assets.py). NOTA: nu.py no existe en el árbol (referencia vieja).

Decisiones cerradas:
1. **Esquema**: `UNIQUE (library_id, name)` en `asset.asset` Y en `assembly.assembly` (misma migración); `library_id` pasa a **NOT NULL** en ambas.
2. **Migración**: 002 incremental + reflejar el mismo cambio en `001_baseline.sql` (ambas).
3. **URLs**: path anidado por librería — `/asset-database/libraries/<library>/assets/<asset>/...`, `/summary/<library>/<asset>/<variant>`; segmentos aceptan nombre o id (detectar numérico). **Rutas viejas por nombre se ELIMINAN** (sin fallback).
4. **publish_service**: `_resolve_asset`/`_find_asset` exigen librería al resolver por nombre (el payload de publish ya trae library desde migración 008 — solo enhebrarla).
5. **Assembly items**: heredan la librería del publish del assembly (sin campo library por item).
6. **Cliente**: `AssetSummary(asset, library)` — dos posicionales obligatorios, cada uno acepta nombre o id. Rompe todos los ejemplos/scripts existentes → actualizarlos (incl. nu.py).
7. **Paths en disco**: convención de ejemplos pasa a `/assets/<library>/<asset>/<variant>/...` (generate_mockup_assets.py etc.) porque el constraint no evita colisión física entre librerías.

Ver [[migrations-consolidated-2026-07-10]] (próxima migración = 002) y [[published-library-tracking]].
