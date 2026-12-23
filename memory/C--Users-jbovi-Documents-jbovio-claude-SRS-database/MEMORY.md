# Memory index

- [SRS database project overview](srs-database-project-overview.md) — qué son api_database y client_database, dónde viven (D:\steamroller_pipeline\packages\steamroller\), cómo se conectan (HTTP, API_BASE_URL), estado de ramas
- [Esquema y migraciones](srs-db-schema-and-migrations.md) — 9 esquemas PostgreSQL, jerarquía asset/variant/model/look/light/rig/motion/assembly, convenciones version/resource, compatibilidad tri-estado, disciplina de migraciones NNN_*.sql
- [client_database](srs-client-database-library.md) — clientes HTTP, PublishClient (publish/validate/verify), facades AssetSummary/AssemblySummary, ejemplos cube/rock/singleAssembly
- [LV_assets publish examples](lv-assets-publish-examples.md) — replicar assets de D:\Steamroller (olivia*, dojo, etc.) como ejemplos de publish; oliviaHightops listo y validado; API en localhost:81; trampa dry-run con asset nuevo
- [api_database](srs-api-database-server.md) — app Quart, patrón de rutas, publish_service (carry-forward, sin transacciones), repositorios BaseRepository, deploy nginx:81 + hypercorn, problemas conocidos (.env commiteado, sin auth, código stale)
- [Track SHOT](srs-shot-track-design.md) — IMPLEMENTADO 2026-08-12: migración 010_shot.sql + repos/rutas/publisher + client (ShotSummary) + ejemplo singleShot, verificado end-to-end; qué quedó pendiente y fixes de idempotencia en 002/004
- [Track SEQUENCE](srs-sequence-track-design.md) — IMPLEMENTADO 2026-08-13: migración 015 (variant/version/items sin cut + tracks camera/light/layout/previs + links), repos/rutas/publisher/client/SequenceSummary + ejemplo singleSequence (sq020); cámaras sh####_cam N por variante
- [blender_usd tools](blender-usd-tools.md) — bake de referencias a collections + Empties instanciando librerías ocultas, usd_import/usd_export espejo de maya_usd, conversión Z-up/m ↔ Y-up/cm verificada en Blender 4.5
- [Rez PyQt6 package](rez-pyqt6-package.md) — PyQt6 6.4.2 + QtWebEngine para python-3.7 en libraries\PyQt6; tope cp37 real es 6.4.2 (sip >=13.6 sin wheel cp37), pip con -E -s
- [maya_usd tools + openusd](maya-usd-tools-and-openusd.md) — import/export/utils/simple_ui para stages USD en Maya, paquete rez openusd (pxr cp37) y la regla de nunca mezclarlo con entornos que lancen Maya
- [UnrealEngine_examples](srs-unreal-engine-examples.md) — ejemplos publish .fbx/UE (raíz sintética + posterPillar real), bug real: publish_textures(representations=) debe ir por keyword
