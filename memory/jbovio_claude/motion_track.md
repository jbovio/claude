---
name: motion-track
description: "Track \"motion\" hermano de variant (asset y assembly) — IMPLEMENTADO server+cliente 2026-07-31 (migración 008 + baseline); pendiente user aplicar migración + rebuild"
metadata: 
  node_type: memory
  type: project
  originSessionId: 0e92e0cb-c8cf-451f-bae8-6d579ca9603a
  modified: 2026-07-31T14:53:14.327Z
---

Track **motion** al mismo nivel que la variante, para assets Y assemblies. **IMPLEMENTADO 2026-07-31** (server + cliente + ejemplos); pendiente que el usuario aplique la migración y haga rebuild de Docker.

Diseño (acordado 2026-07-30):
- **Plano**: `asset.motion` / `assembly.motion` → `version.motion_version` / `version.assembly_motion_version` (+ junctions en `resource`). Un clip con nombre (walk/run/idle) = una motion; `UNIQUE (asset_id|assembly_id, name)`.
- **Pin de procedencia opcional**: `motion_version.variant_version_id` y `assembly_motion_version.assembly_variant_version_id` (FK nullable, ON DELETE SET NULL) = contra qué snapshot se animó; guard 16b valida que pertenezca al mismo asset/assembly.
- **Assembly = paquete único** (archivos del set como recursos), NO receta por miembro.
- NO bump de variant_version, NO composición — track hermano.

Implementado:
- **SQL**: `008_motion_track.sql` (tablas, índices, triggers updated_at, guards project/library/pin, cascade extendido) + reflejado en `001_baseline.sql`; `reset_test_data.sql` + service actualizados; README migraciones.
- **Server**: repos (Motion/AssemblyMotion + versions + resources, registrados en __init__ de subpaquetes), rutas `motions.py`/`motion_versions.py`/`assembly_motions.py` (+ junctions genéricas `_register_junction('motion'…)`/`('assembly-motion'…)` en resources.py — recursos devuelven lista plana), publish_service: `publish_motion`/`validate_motion`/`publish_assembly_motion`/`validate_assembly_motion` (motion_resources REQUERIDO; pin: id explícito > variant_name+número > variant_name→latest), endpoints `POST /publish/motion[/validate]`, `/publish/assembly-motion[/validate]`.
- **Cliente**: modelos motion.py, `MotionClient`, `ResourceClient.link_to/get_resources_by_(assembly_)motion_version`, `PublishClient.publish_motion/publish_assembly_motion`, facades: `AssetSummary.motions/.motion()/.next_motion_version()` + `MotionSummary.pinned_variant_version()`, `AssemblySummary.motions/.motion()/.next_motion_version()` + `AssemblyMotionSummary.pinned_assembly_variant_version()` (usa `AssemblyClient.get_version(id)`, nuevo).
- **Ejemplos**: `examples/motions/001_publish_motion.py`, `examples/singleAssembly/004_publish_motion.py`.

Fuera de alcance (decidido): library_catalog y variant_summary NO listan motions; sin tablas de compatibilidad motion↔rig.
