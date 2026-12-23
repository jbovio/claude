---
name: version-project-link
description: "Decision to stamp each version row with the project it was published in (published_project_id), so adopted assets attribute new versions to the new project"
metadata: 
  node_type: memory
  type: project
  originSessionId: d193a291-d512-4ef7-a15c-77ddb0df216d
---

Necesidad: cuando un asset trabajado en proyecto A es retomado por proyecto B, las versiones nuevas deben quedar ligadas a B (las de A intactas). Hoy `asset_project` (M:N) liga asset↔proyecto, pero las tablas de versión no tienen proyecto.

**Diseño elegido (2026-06-29):** FK directa `published_project_id INTEGER NOT NULL REFERENCES project.project(id)` en las **7 tablas de versión** (variant_version, model_version, representation_model_version, look_version, look_variant_version, look_representation_version, texture_version). NO tabla puente (una versión pertenece a un solo proyecto). LODs son resources, no hay lod_version.

Plan: migración `005_version_project_link.sql` que agrega la columna directamente como `NOT NULL` + FK + índice en las 7 tablas. **SIN backfill**: el usuario va a borrar la DB y republicar desde cero (2026-06-29), así que no hay datos viejos que migrar (ADD COLUMN NOT NULL no falla en tablas vacías). + trigger opcional `assert_project_in_asset`. Server: enhebrar `project_id` (ya en alcance) en cada `*_version_repo.create()` de `publish_service.py` + agregar la columna al INSERT de los 7 repos. `_publish_asset_variant` ya corre `_ensure_project` antes de crear versiones, así que la asociación B se auto-crea.

Pendiente al implementar: `publish_textures` hoy NO recibe `project_id` — se decidió **agregárselo** (client `publish_client.py` + servicio/ruta server), requerido, igual que model/look.

Estado (2026-06-29): IMPLEMENTADO, pendiente que el usuario corra `run_migrations.py` (recreate desde cero) y republique. Archivos:
- Migración `migrations/007_version_project_link.sql` (ADD COLUMN NOT NULL+FK+índice en las 7 tablas, idempotente; + 7 triggers BEFORE INSERT `version.check_*_version_project` que validan que published_project_id esté en asset_project del asset). NOTA: 005 y 006 ya existían (005_drop_variant_type, 006_drop_status_default); mi migración es la 007.
- 7 repos en `repositories/version/*_version_repo.py`: `create()` ahora recibe `published_project_id: int` (3er posicional) y lo mete en el INSERT.
- `publish_services/publish_service.py`: enhebrado `published_project_id=project_id` en los 13 version creates (publish_model/models/look/looks/_publish_asset_variant/_attach_textures). `publish_textures` ahora exige `project_id` y corre `_ensure_project`; `_attach_textures` recibe `project_id` (keyword-only).
- Client `publish_client.py`: docstring de `publish_textures` actualizado (project_id requerido, fluye por **shared).
- Ejemplos de texturas actualizados con PROJECT_ID: rock/publish_textures.py + replicate_rock_publishes/003/005/007.
Nota pgAdmin/psql (2026-06-29): los comentarios decorativos Unicode (cajas/flechas) ANTES de un CREATE FUNCTION rompían el pegado en psql (se comían el salto de línea y CREATE quedaba dentro del comentario -> 'syntax error at LANGUAGE'). FIX: 007 reescrito 100% ASCII y el combinado `_rebuild_all_001-007.sql` también se limpió a ASCII (solo comentarios, SQL intacto). El `_rebuild_all_001-007.sql` tiene el DROP SCHEMA reset ACTIVO al inicio (conserva project + user). En el primer intento las columnas+índices SÍ se aplicaron; solo fallaron los triggers (opcionales). Reaplicar el 007 corregido es idempotente.

Nota: las copias legacy `core_database/9.9.99_dev - Copy` y `TEMP_9.9.99_dev` NO se tocaron (arquitectura vieja con lod_version). No hay INSERT directo a version.* en seeds. Todos los .py compilan (py_compile OK).

Consolidación (2026-06-29): tras verificar los 7 triggers en la DB, se squashearon las migraciones 001-007 en un único `001_baseline.sql` con el estado final (rama look profunda, status sin default, published_project_id NOT NULL en las 7 version tables, 6 tablas _link, 7 check-triggers, cascade-delete profundo). ASCII puro, idempotente, FKs en orden validado (35 tablas). Los archivos 002-007 + baseline viejo + dump viejo se movieron a `migrations/_archive_pre_consolidation_2026-06-29/`. run_migrations.py ahora corre solo el 001. README de migrations actualizado. La DB actual del usuario (construida con la cadena vieja) ya es funcionalmente equivalente; el consolidado es para rebuilds futuros.

Relacionado: [[step_layer_migration]], [[look_texture_hierarchy]], [[variant-version-composition]], [[prefers-assetsummary-facade]].
