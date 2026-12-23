---
name: srs-database-project-overview
description: "Qué es el proyecto SRS asset database (api_database + client_database), dónde viven los repos y su estado"
metadata: 
  node_type: memory
  type: project
  originSessionId: c125898c-81dc-4946-a7f6-7764e220edfb
  modified: 2026-08-31T18:49:10.146Z
---

Proyecto: **asset database del pipeline de Steamroller Animation** (org GitHub `steamroller-animation-pipeline`). Dos repos que trabajan juntos:

- **api_database** — servidor REST (Quart async + Hypercorn + Nginx + psycopg3 pool, Docker Compose) sobre PostgreSQL externo. Ruta local: `D:\steamroller_pipeline\packages\steamroller\api_database`. Contiene `database_GunicornDocker/api_database/` (capa web, hot-mounted) y `database_GunicornDocker/core_database/` (capa de datos: repositorios SQL, migraciones, publish_services; se COPY-a dentro de la imagen Docker — cambios ahí requieren rebuild).
- **client_database** — librería Python cliente (solo HTTP vía `requests`, sin SQL) distribuida como paquete Rez. Ruta local: `D:\steamroller_pipeline\packages\steamroller\client_database\9.9.99_dev` (carpeta dev; `package.py` dice version 1.0.12, name `client_database`, requires: general_utils, shotgun_api3, sgtk, requests, python).

Conexión entre ambos: **solo HTTP** con contrato de rutas `/asset-database/...`. El cliente lee `API_BASE_URL` (Rez lo setea; en la máquina del usuario apunta a `http://localhost:81`; el servidor del estudio es `http://10.100.0.43:81`). Nginx publica el puerto **81:80** (docker-compose; el README dice 80 — desactualizado). PostgreSQL NO está en el compose; credenciales en `api_database/.env` (DB_HOST, DB_PORT, DB_NAME=asset_database, DB_USER, DB_PASSWORD).

Estado a 2026-08-06: ambos repos en la rama `feature/PIPELINE-2185-motion` (motion track recién añadido). client_database tiene cambios sin commitear (package.py apunta API_BASE_URL a localhost:81 en vez del servidor del estudio). Historial reciente: compatibility (PIPELINE-2134), assemblies (PIPELINE-2147), light branch + library-scoped identity, motion (PIPELINE-2185).

Docs clave (en api_database/docs/): `Architecture_api_database_and_client_database.md` (visión general, PARCIALMENTE desactualizado: describe el modelo viejo con LODs/representation tables), `COMPATIBILITY.md` + `COMPATIBILITY_GUIDE.md` (sistema de compatibilidad, vigentes). La fuente de verdad del esquema es [[srs-db-schema-and-migrations]]. Detalle del cliente: [[srs-client-database-library]]. Detalle del API: [[srs-api-database-server]].

El directorio de trabajo de Claude (`C:\Users\jbovi\Documents\jbovio_claude\SRS_database`) NO es un repo git — es una carpeta de documentación/diagramas del esquema (los repos reales de código están en D:). Contiene: `asset.mmd`/`assembly.mmd` (ER puntuales de esos dos tracks), `asset_sandbox.mermaid` y `asset_sandbox_er.mermaid` (flowchart y ER detallado completos, actualizados a migración 016, incluyen SEQUENCE/SHOT/editorial), y `guia_cube.html` (guía standalone "Anatomy of a Publish" que camina un publish real del asset "cube" y lo extiende a assembly/sequence/shot). Ver [[srs-db-schema-and-migrations]] para el detalle de las migraciones que documentan.
