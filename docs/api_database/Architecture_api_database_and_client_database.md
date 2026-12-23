# Architecture: `api_database` and `client_database`

> Document for the team. Explains in a simple way what each package does, how each
> one is built and, above all, **how they connect to each other**.

---

## 1. Summary in one sentence

- **`api_database`** is the **server**: a REST API that stores and queries the
  pipeline asset catalog in a PostgreSQL database.
- **`client_database`** is the **client**: a Python library that the rest of the
  pipeline (Maya, ShotGrid, scripts) uses to talk to that API **without having to
  write HTTP requests by hand**.

In other words: `client_database` **calls** `api_database` **over HTTP**, and
`api_database` **reads from and writes to** PostgreSQL. The client never touches
the database directly — it always goes through the API.

```
   Pipeline tools (Maya, ShotGrid, scripts)
                     │
                     │  import and use
                     ▼
        ┌────────────────────────────┐
        │      client_database        │   ← Python library (Rez package)
        │  AssetClient, PublishClient │
        └────────────────────────────┘
                     │
                     │  HTTP (requests)  →  API_BASE_URL
                     ▼
        ┌────────────────────────────┐
        │        api_database         │   ← REST server (Quart + Hypercorn + Nginx)
        │   routes → SQL repositories │
        └────────────────────────────┘
                     │
                     │  psycopg3 (async pool)
                     ▼
        ┌────────────────────────────┐
        │   PostgreSQL (external)     │   ← the asset catalog
        └────────────────────────────┘
```

---

## 2. Why are they separated?

Separating the client from the server has several advantages:

| Benefit | Explanation |
|-----------|-------------|
| **A single point of DB access** | Only the API knows the credentials and the SQL. Tools don't need to know anything about PostgreSQL. |
| **Security / control** | If the database schema changes, it's fixed in a single place (the API) without touching every tool. |
| **Ease of use** | The artist or TD calls `pub.publish(...)` in Python; no HTTP or SQL to write. |
| **Independent deployment** | The API runs on a server with Docker; the client is distributed as a Rez package to each machine. |

---

## 3. `api_database` — the server (in detail)

### 3.1 What is it?

An **asynchronous REST API** that exposes the asset catalog over HTTP. It is built
with:

- **Quart** — async web framework (Flask-compatible).
- **Hypercorn** — the server that runs the app (4 workers).
- **psycopg 3** — PostgreSQL driver with an **async connection pool**.
- **Nginx** — reverse proxy in front of the app.
- **Docker Compose** — orchestrates everything (nginx + app).

### 3.2 The three layers

The API is a thin layer over the data logic. Each route delegates to a repository
class; **the routes layer contains no SQL**.

```
HTTP  →  app/routes/   (Quart Blueprints: translate HTTP ↔ Python calls)
            │
            ▼
       core_database/repositories/   (all the SQL logic: AssetRepository, etc.)
            │
            ▼
       PostgreSQL
```

- **`app/`** — the web layer. One *blueprint* (routes file) per entity:
  `assets.py`, `variants.py`, `lods.py`, etc. Each function receives the HTTP
  request, calls the repository and returns JSON.
- **`core_database/`** — the data layer. Contains the repositories (CRUD per
  entity), the connection, the schema migrations and the publishing services.

> **Deployment detail:** `core_database/` is **bundled inside** the API's Docker
> image (`COPY` to `/usr/src/core_database`, on `PYTHONPATH=/usr/src`). Docker
> Compose **hot-mounts** only the `api_database/` folder (the app layer), so
> changes to the routes are reflected on restart without rebuilding the image;
> changes to `core_database/` do require rebuilding.

### 3.3 Folder structure

```
api_database/
├── docker-compose.yml          # services: nginx + assetdatabase
├── .env                        # DB credentials (NOT committed)
├── nginxDocker/                # Nginx image: conf + static page + 404
├── database_GunicornDocker/
│   ├── Dockerfile              # python:3.12.3, installs requirements,
│   │                           #   copies core_database to /usr/src/core_database
│   ├── api_database/           # ← the Quart app (hot-mounted)
│   │   ├── wsgi.py             #   app = create_app()
│   │   ├── requirements.txt    #   Quart, hypercorn, psycopg, psycopg-pool, dotenv
│   │   └── app/
│   │       ├── __init__.py     #   "app factory": registers the blueprints
│   │       ├── db.py           #   per-request connection from the async pool
│   │       └── routes/         #   one blueprint per entity + service routes
│   └── core_database/          # ← data layer (copied into the image)
│       ├── connection.py       #   async psycopg3 pool (reads DB_* from env)
│       ├── base.py             #   BaseRepository (generic CRUD)
│       ├── run_migrations.py   #   applies migrations/NNN_*.sql in order
│       ├── migrations/         #   SQL — single source of truth for the schema
│       ├── repositories/       #   repos per entity (asset, version, resource…)
│       ├── publish_services/   #   multi-repo publishing services
│       └── services/           #   lod_service, representation_service, cleanup
└── test/                       # load testing with Locust
```

### 3.4 How a request travels internally

Take `GET /asset-database/assets/5`:

1. **Nginx** receives the request on port `80` and forwards (proxies) it to the
   app on the internal port `8000`.
2. **Hypercorn** hands the request to the **Quart** app.
3. The `assets_bp` blueprint has the route `assets/<int:asset_id>` registered →
   runs the `get_asset` function.
4. The function requests a connection from the **pool** (`get_db()`), creates an
   `AssetRepository(db)` and calls `repo.get_by_id(5)`.
5. The repository runs the SQL against PostgreSQL and returns the record.
6. The function converts it to JSON and responds. When the request finishes, the
   connection is **returned to the pool** (not closed).

Real (simplified) route code:

```python
# app/routes/assets.py
@assets_bp.get('/asset-database/assets/<int:asset_id>')
async def get_asset(asset_id):
    repo = AssetRepository(await get_db())
    asset = await repo.get_by_id(asset_id)
    if not asset:
        return jsonify({'error': 'Asset not found'}), 404
    return jsonify(asset)
```

### 3.5 The connection pool (important)

Instead of opening/closing a connection for each request (slow), the app keeps an
**async pool** of reusable connections:

```python
# app/db.py
async def get_db():
    if 'db' not in g:                  # g = current request context
        pool = await get_pool()
        g.db = await pool.getconn()    # take a connection from the pool
    return g.db

async def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        pool = await get_pool()
        await pool.putconn(db)         # return it to the pool when done
```

### 3.6 The data model

Six PostgreSQL schemas (`user`, `project`, `asset`, `version`, `resource`,
`type`) with this hierarchy:

```
asset.asset
  ├─ asset.asset_variant            (model/look variants of an asset)
  │    ├─ version.variant_version   ── composes the current model/look/texture versions
  │    ├─ version.model_version      (independent track per variant)
  │    ├─ version.look_version       (independent track per variant)
  │    └─ asset.asset_representation (hero, proxy…; has type + lod_type + step)
  │         ├─ version.representation_version
  │         └─ asset.asset_lod
  │              ├─ version.lod_version
  │              └─ version.texture_version  (independent track per LOD)
  └─ asset.asset_project            (M:N asset ↔ project relationship)

resource.resource ── linked to any version level via junction tables
type.asset_type   ── classification (character, environment, …)
```

- All tables have audit columns: `id`, `uuid`, `created_at`, `updated_at`,
  `created_by`, `modified_by`.
- The `sg_id` (ShotGrid IDs) are unique optional integers for integrating with ShotGrid.
- **The schema is "migration-driven":** every change is a new numbered file
  `migrations/NNN_*.sql`, idempotent and **append-only** (an already-applied
  migration is never edited). It is recreated from zero with `python run_migrations.py`.

### 3.7 The routes (endpoints)

They all hang off the `/asset-database/` prefix. Each entity exposes the standard
CRUD plus lookups by `name` and `sg/<sg_id>`. Summary:

| Method | Route | Description |
|--------|------|-------------|
| GET | `/asset-database/` | Health check / service status |
| GET/POST | `/asset-database/assets` | List or create assets |
| POST | `/asset-database/assets/get-or-create`, `/asset-database/assemblies/get-or-create` | The existing asset / assembly, or a new empty one: its id / uuid before the first publish |
| GET/PUT/DELETE | `/asset-database/assets/<id>` | Read, update or delete an asset |
| GET | `/asset-database/assets/name/<name>` | Look up asset by name |
| GET | `/asset-database/assets/sg/<sg_id>` | Look up asset by ShotGrid ID |
| GET | `/asset-database/assets/<id>/validate-delete` | Simulate the cascade delete |
| DELETE | `/asset-database/assets/<id>/full` | Cascade delete (asset + everything related) |
| GET/POST | `/asset-database/projects` | Project management |
| GET/POST/PATCH/DELETE | `/asset-database/asset-types` | Asset types |
| GET/POST/PATCH/DELETE | `/asset-database/libraries` | Libraries |
| GET | `/asset-database/asset-library` | asset-library view (filterable, e.g. `?lod_type=proxy`) |
| GET | `/asset-database/asset-publish-summary` | Publish summary view |
| GET/POST | `/asset-database/variants` `/representations` `/lods` `/resources` | Management of each level |
| GET/POST | `/asset-database/users` | User management |
| GET/POST | `/asset-database/{asset,variant,model,look,representation,lod,texture}-versions` | Per-level version tracks |
| POST | `/asset-database/{representation-service,lod-service,publish-lod-version,add-lod-version}` | Multi-step publishing operations |

### 3.8 How to run it locally

```bash
cd api_database
# create .env with the DB credentials
docker compose up --build
```

The API becomes available at `http://localhost/asset-database/` (through Nginx).
Check:

```bash
curl http://localhost/asset-database/
# {"status": "ok", "service": "steamroller-asset-database-api"}
```

Environment variables (in `.env`, read by `docker-compose.yml`):
`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`.

> **Note:** PostgreSQL is **not** part of the Docker Compose stack. The app
> connects to an external database using those credentials.

---

## 4. `client_database` — the client (in detail)

### 4.1 What is it?

A **Python library** that wraps the API. Instead of building URLs and HTTP
requests, the pipeline uses typed classes with clear methods. It is distributed as
a **Rez package** (`client_database` v1.0.12).

### 4.2 The central piece: `ApiClient` (`http.py`)

All client classes inherit from `ApiClient`, which takes care of:

- Storing the API's `base_url`.
- Building the full URLs.
- Making the HTTP calls with the `requests` library (`_get`, `_post`, `_put`,
  `_patch`, `_delete`).
- **Translating HTTP errors into Python exceptions**:
  - `404` → `NotFoundError`
  - `409` → `ConflictError`
  - any other error → `ApiError`

```python
# http.py (simplified)
class ApiClient:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    @classmethod
    def from_env(cls):
        base_url = os.getenv("API_BASE_URL")   # ← this is the connection
        if not base_url:
            raise ValueError("The environment variable API_BASE_URL is not set")
        return cls(base_url)

    def _get(self, path, params=None):
        response = requests.get(self._url(path), params=params)
        return self._handle_response(response)
```

### 4.3 The client classes

One class per entity. Each one translates Python methods into calls to an endpoint:

| Class | What it does |
|-------|----------|
| `AssetClient` | CRUD of assets (by id, name, `sg_id`) |
| **`PublishClient`** | **Full publishing flow** (see below) |
| `VariantClient` | Variants + variant versions + composition |
| `ModelVersionClient` / `LookVersionClient` | model / look version tracks (per variant) |
| `RepresentationClient` | Representations |
| `LodClient` | LODs |
| `TextureVersionClient` | Texture version track (per LOD) |
| `ResourceClient` | Resources (files) and their link to any version level |
| `AssetTypeClient` | Asset types |
| `LibraryClient` / `AssetLibraryClient` | Libraries + asset-library view |
| `ProjectClient` | Projects |
| `AssetPublishSummaryClient` | Publish summary view |
| `UserClient` | Users |

The JSON responses from the API are automatically converted into **typed
dataclasses** (`Asset`, `AssetVariant`, `LodVersion`, `Resource`, `PublishResult`,
etc.), so the code consuming the client works with objects, not dictionaries.

### 4.4 The `PublishClient` (the crown jewel)

Publishing an asset involves creating/updating many entities in order:
asset → variant → representation → LOD → versions → resources. Doing it "by hand"
with separate endpoints is tedious and error-prone.

`PublishClient.publish(...)` does it **all in a single call**:

- **Resolve-or-create**: for asset / variant / representation / LOD, it looks up
  by id, name or `sg_id`; if it doesn't exist, it creates it.
- **Independent version tracks**: model and look per variant, textures per LOD.
  The variant version *composition* carries forward whatever was not republished.
- **Multiple resources per level** via `*_resources=[{path, type, data}, …]`.
- **`dry_run=True`** (or `validate(...)`): resolves everything and computes the
  next version numbers **without writing** to the database.
- **`publish_shading(...)`**: one publish session of a look — its USDs, the
  binding and whatever texture maps / texture sets changed (see
  `MATERIALS_AND_TEXTURES.md`).

Internally, `PublishClient` **composes** the other clients (`AssetClient`,
`VariantClient`, etc.) and calls the API step by step. It returns a
`PublishResult` with the resulting ids and version numbers.

### 4.5 How it is installed and configured

With Rez:

```bash
rez env client_database
```

Outside Rez, it's enough to add `python/` to the `PYTHONPATH`:

```python
import sys
sys.path.insert(0, "/path/to/client_database/9.9.99_dev/python")
```

The Rez `package.py`, on resolve, adds `bin/` to the `PATH`, `python/` to the
`PYTHONPATH` and **sets `API_BASE_URL`** (default `http://localhost` — it must be
edited or overridden to point at the real API server).

---

## 5. How they connect (the key part)

### 5.1 The single connection point: `API_BASE_URL` + HTTP

The connection between both packages is **not** a code import nor a shared DB. It
is purely **HTTP**:

1. The client reads the environment variable **`API_BASE_URL`** (e.g.
   `http://localhost` or `http://10.100.0.43:81`).
2. It builds the HTTP requests from that URL + the endpoint route.
3. The API receives those requests (via Nginx), processes them and responds JSON.
4. The client converts that JSON into Python objects.

```
client_database                         api_database
───────────────                         ────────────
AssetClient.from_env()
   └─ reads API_BASE_URL ──────────────► (the server URL)

client.get_asset(5)
   └─ requests.GET
        {API_BASE_URL}/asset-database/assets/5
                          │  HTTP
                          └──────────────► Nginx :80
                                              └─► Quart/Hypercorn :8000
                                                    └─► AssetRepository.get_by_id(5)
                                                          └─► SELECT … FROM asset.asset
                          ◄────────── JSON ──────────────┘
   ◄─ Asset.from_dict(json)
```

> **Important:** the API and the client share a single **contract**: the routes
> and the shape of the JSON. If the API changes a route or a JSON field, the
> client must be updated so they keep understanding each other. They don't share
> code at runtime — only this HTTP contract.
>
> *(Note: `core_database` is conceptually shared code — the API bundles it inside
> its Docker image. The client does NOT use it; the client only speaks HTTP.)*

### 5.2 Shared contract: the routes

The client method and the API route are **mirror images** of each other:

| Client (`client_database`) | → HTTP → | API (`api_database`) |
|-----------------------------|----------|----------------------|
| `AssetClient.get_asset(5)` | `GET /asset-database/assets/5` | `assets.py → get_asset()` |
| `AssetClient.list_assets()` | `GET /asset-database/assets` | `assets.py → list_assets()` |
| `AssetClient.create_asset(...)` | `POST /asset-database/assets` | `assets.py → create_asset()` |
| `AssetClient.get_or_create_asset(...)` | `POST /asset-database/assets/get-or-create` | `assets.py → get_or_create_asset()` |
| `AssemblyClient.get_or_create(...)` | `POST /asset-database/assemblies/get-or-create` | `assemblies.py → get_or_create_assembly()` |
| `AssetClient.get_asset_by_name("X")` | `GET /asset-database/assets/name/X` | `assets.py → get_asset_by_name()` |
| `AssetClient.delete_asset_full(5)` | `DELETE /asset-database/assets/5/full` | `assets.py → delete_asset_full()` |

### 5.3 End-to-end error handling

Errors also respect the HTTP contract:

```
API: the asset doesn't exist   →  responds 404 {"error": "Asset not found"}
        │
        ▼
Client: _handle_response sees the 404  →  raises NotFoundError("Asset not found")
        │
        ▼
Pipeline code:  try / except NotFoundError
```

---

## 6. Full end-to-end example

### From the pipeline code

```python
from steamroller.tools.client import AssetClient, PublishClient

# 1) Read an asset
client = AssetClient.from_env()             # uses API_BASE_URL
asset  = client.get_asset_by_name("Character_Hero")

# 2) Publish a new version
pub = PublishClient.from_env()
result = pub.publish(
    asset_name="Character_Hero",
    asset_type_name="character",
    variant_name="default",
    variant_version_name="v001",
    user_id=4,
    representation_name="hero",
    lods=[
        {"name": "high", "resource_path": "/mnt/assets/Character_Hero/model_v001.usd"},
    ],
)
print(result.asset_id, result.variant_version_number)
```

### What happens under the hood

```
pub.publish(...)
  │
  ├─ AssetTypeClient   → GET/POST /asset-database/asset-types      (resolve-or-create)
  ├─ AssetClient       → GET/POST /asset-database/assets           (resolve-or-create)
  ├─ VariantClient     → GET/POST /asset-database/variants
  ├─ RepresentationClient → GET/POST /asset-database/representations
  ├─ LodClient         → GET/POST /asset-database/lods
  ├─ (version clients) → POST .../{model,look,lod,texture}-versions
  └─ ResourceClient    → POST /asset-database/resources

   each HTTP call  →  Nginx  →  Quart  →  Repository  →  PostgreSQL

  ← PublishResult (ids + version numbers)
```

A single Python call translates into **several** HTTP requests coordinated by
`PublishClient`, each one served by the API and persisted in PostgreSQL.

---

## 7. Quick comparison table

| | `api_database` | `client_database` |
|--|----------------|-------------------|
| **Role** | Server (provides data) | Client (consumes data) |
| **Language/Stack** | Quart + Hypercorn + Nginx + psycopg3 | Python + `requests` |
| **Runs on** | Server, via Docker Compose | Each pipeline machine, via Rez |
| **Talks to** | PostgreSQL (SQL) | `api_database` (HTTP) |
| **Knows the DB credentials** | Yes (`.env`) | No |
| **Configuration point** | `.env` (`DB_*`) | `API_BASE_URL` |
| **Entry point** | `wsgi.py` → `create_app()` | `from steamroller.tools.client import ...` |
| **Distribution** | Docker image | Rez package (v1.0.12) |

---

## 8. Quick glossary

- **Quart**: async Python web framework (like Flask but asynchronous).
- **Hypercorn**: server that runs the Quart app (async equivalent of Gunicorn).
- **Nginx**: reverse proxy; receives traffic on port 80 and passes it to the app.
- **psycopg 3**: Python driver for PostgreSQL.
- **Connection pool**: a set of reusable DB connections, so a new one isn't opened
  on every request.
- **Blueprint**: in Quart/Flask, a group of related routes (e.g. all the `assets`
  ones).
- **Repository**: a class that encapsulates the SQL of an entity (`AssetRepository`).
- **Rez**: the pipeline's package/environment manager; resolves dependencies and
  environment variables.
- **`sg_id`**: ShotGrid ID, to link records with ShotGrid.
- **LOD**: *Level of Detail* (a model's level of detail).

---

## 9. Related repositories

- **`api_database`** — the REST API (server).
- **`client_database`** — the Python client library.
- **`core_database`** — data/repository layer that the API wraps (bundled inside
  the API's Docker image).
