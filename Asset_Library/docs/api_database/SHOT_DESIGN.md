# SHOT track — design draft

Status: **IMPLEMENTADO** (2026-08-12) — Fases 1-4 completas y verificadas end-to-end
contra localhost:81 (migraciones `010_shot.sql` + `011_shot_layout.sql` +
`012_shot_previs.sql` + `013_shot_track_cut.sql` + `014_shot_version_track_links.sql`
aplicadas, API + publisher + client + ejemplo `database_examples/.../singleShot/`;
tracks previs/layout/camera/light, links de composicion version->tracks, ejemplo en
orden de produccion). Las decisiones abiertas de la seccion 6b
se resolvieron con las recomendaciones tal cual (sg_id: si; track publish:
resolve-or-create; link a light rigs de assets: diferido; looksets: dia 1). Pendiente
de la Fase 3: el endpoint agregado `GET /summary/shot/...` (el facade ShotSummary
funciona con llamadas lazy y no lo requiere — queda como optimizacion futura).

---

## 1. Concepto

Un **shot** es la unidad de trabajo de produccion (ep/sq/sh). Se parece a un assembly:

- Tiene **variantes** y **versiones publicadas** (snapshots inmutables).
- Su version es una **receta**: una fila por elemento usado (assets y assemblies pinneados
  a versiones publicadas exactas), igual que `assembly_variant_item`.

Y se diferencia en dos cosas:

1. **Contexto de produccion**: un shot pertenece a una *sequence*, que pertenece a un
   *episode*, que pertenece a un *project*. Los assets/assemblies viven en libraries;
   los shots viven en la estructura editorial del proyecto.
2. **Tracks por disciplina**: camera, lighting (y a futuro vfx, matte painting, anim
   per-shot) versionan de forma independiente de la receta — mismo patron que `motion`
   (track hermano, plano, con pin opcional de procedencia).

Alcance de la primera iteracion: **layout (receta) + camera + lighting**. VFX y matte
painting quedan disenados como "mas tracks del mismo patron" en migraciones futuras.

---

## 2. Esquema propuesto (3 schemas nuevos: `episode`, `sequence`, `shot` — 10o-12o del catalogo)

Cada entidad en su propio schema, siguiendo el patron existente (`asset.asset`,
`assembly.assembly`): `episode.episode`, `sequence.sequence`, `shot.shot`.

### 2.1 Contexto de produccion

DECIDIDO: episode y sequence son OPCIONALES en la cadena (un proyecto puede tener shots
sueltos, o secuencias sin episodio). El ancla dura es siempre el project.

```
project.project
  └─ episode.episode        UNIQUE(project_id, name)               -- ep101 (opcional)
      └─ sequence.sequence  project NOT NULL, episode opcional     -- sq010 (opcional)
          └─ shot.shot      project NOT NULL, sequence opcional    -- sh0020
```

- `episode.episode`   — id/uuid/audit, `project_id NOT NULL`, `name`, `sg_id?` (abierto §6.5).
- `sequence.sequence` — `project_id NOT NULL`, `episode_id NULL`, `name`,
  guard: si `episode_id` no es NULL, su project debe coincidir con `project_id`.
- `shot.shot`         — `project_id NOT NULL`, `sequence_id NULL`, `name`,
  `library_id NOT NULL` (los publishes necesitan un root de archivos y el guard de
  publicacion existente exige library), `cut_in INTEGER NULL`, `cut_out INTEGER NULL`
  (valores editoriales VIGENTES, mutables; ver 2.2 para el snapshot por version),
  `data JSONB` (fps, handles, notas editoriales).
  Guard: si `sequence_id` no es NULL, el project de la sequence debe coincidir.

Identidad con padre opcional (UNIQUE normal no sirve porque NULL != NULL): par de
indices UNIQUE parciales por tabla —

```sql
-- sequence
UNIQUE (episode_id, name)  WHERE episode_id IS NOT NULL
UNIQUE (project_id, name)  WHERE episode_id IS NULL
-- shot
UNIQUE (sequence_id, name) WHERE sequence_id IS NOT NULL
UNIQUE (project_id, name)  WHERE sequence_id IS NULL
```

El "codigo" completo (`ep101_sq010_sh0020`) se deriva de la cadena, no se almacena.

### 2.2 Variantes y versiones (espejo exacto de assembly)

```
shot.shot
  └─ shot.variant                       UNIQUE(shot_id, name)      -- 'main' por defecto
      └─ version.shot_variant_version   UNIQUE(variant, version)
           status, published_project_id NOT NULL, published_library_id NOT NULL,
           cut_in INTEGER NULL, cut_out INTEGER NULL   -- SNAPSHOT del cut al publicar
           + resource.shot_variant_resource (junction)
```

Mismas convenciones que `version.assembly_variant_version`: snapshots de publicacion,
guards BEFORE INSERT de project/library, sin default en status.

DECIDIDO — cut_in/cut_out como columnas propias, en dos niveles:
- `shot.shot.cut_in/cut_out` = el cut editorial VIGENTE (mutable, lo actualiza editorial).
- `version.shot_variant_version.cut_in/cut_out` = snapshot congelado al publicar (el
  publish_service copia los valores del shot en ese momento), para saber contra que cut
  se armo cada version. Historial del cut = historial de versiones.

### 2.3 La receta — elementos usados en el shot

`version.shot_variant_item` — una fila por instancia miembro, copiando el patron
post-009 de assembly (miembro asset XOR miembro assembly):

| columna | nota |
|---|---|
| `shot_variant_version_id` | FK ON DELETE CASCADE |
| `variant_version_id` | miembro ASSET (snapshot completo) |
| `member_assembly_variant_version_id` | miembro ASSEMBLY (sub-receta publicada) |
| `instance_name` | nombre del prim USD, UNIQUE por version |
| `data JSONB` | transform overrides, visibilidad, etc. |

CHECK exactamente-uno entre los dos pins. No hace falta guard de auto-referencia
(un shot no puede ser miembro de otro shot — no hay nesting de shots).

`version.shot_variant_item_look` — espejo de `assembly_variant_item_look`
(UNIQUE(item, lookset), guards de pertenencia al snapshot). Lighting cambia looks
por shot con frecuencia, asi que entra desde el dia 1 (abierto §6.8).

### 2.4 Track CAMERA (plano, patron motion — DECIDIDO: pertenece a la VARIANTE)

Los tracks cuelgan de `shot.variant`, no del shot: cada variante del shot lleva sus
propias camaras/lighting. (Consecuencia aceptada: una variante nueva no hereda los
tracks de otra; si comparten camara, se re-publica bajo la variante nueva.)

```
shot.variant
  └─ shot.camera                        UNIQUE(shot_variant_id, name)  -- 'main', 'witness01'
      └─ version.shot_camera_version    UNIQUE(camera_id, version)
           status, published_*,
           shot_variant_version_id NULL -- pin de procedencia (contra que receta/version
                                        --   se armo la camara), ON DELETE SET NULL,
                                        --   guard: debe ser version de la MISMA variante
      └─ resource.shot_camera_resource  -- .usd de camara, .abc, etc.
```

Multiples camaras por variante = multiples filas en `shot.camera` (por nombre). Los
datos de lente/encuadre viven en el archivo publicado y/o `resource.data JSONB`.

### 2.5 Track LIGHTING (mismo patron, tambien por VARIANTE)

```
shot.variant
  └─ shot.light                         UNIQUE(shot_variant_id, name)  -- 'main'
      └─ version.shot_light_version     UNIQUE(light_id, version)
           status, published_*,
           shot_variant_version_id NULL -- pin: receta contra la que se ilumino
           shot_camera_version_id NULL  -- pin: camara contra la que se ilumino (opc.)
                                        -- guards: ambos pins de la MISMA variante
      └─ resource.shot_light_resource   -- light rig USD del shot, AOVs config, etc.
```

Refinamiento futuro (no dia 1): tabla link `shot_light_version -> light_variant_version`
para registrar que light rigs de ASSETS se instanciaron en el lighting del shot
(abierto §6.7).

### 2.6 Track LAYOUT (IMPLEMENTADO 2026-08-12, migracion `011_shot_layout.sql`)

Primer track "futuro" materializado, mismo molde que camera:

```
shot.variant
  └─ shot.layout                        UNIQUE(shot_variant_id, name)  -- 'main'
      └─ version.shot_layout_version    UNIQUE(layout_id, version)
           status, published_*,
           shot_variant_version_id NULL -- pin: receta contra la que se trabajo
      └─ resource.shot_layout_resource
```

Distincion clave: la RECETA (shot_variant_version + items) sigue siendo la lista
versionada de QUE hay en el shot (pins de miembros); el track layout versiona los
ARCHIVOS del departamento (blocking, set dressing, overrides de placement) SIN
re-publicar la receta. Publisher: `POST /publish/shot-layout` (+ validate), mismo
contrato que shot-camera. Cascade delete extendido (011 reemplaza las funciones de
010 con CREATE OR REPLACE). Ledger: rama `shot_layout` (15 tablas).

### 2.7 Track PREVIS (IMPLEMENTADO 2026-08-12, migracion `012_shot_previs.sql`)

Mismo molde que layout (`shot.previs` -> `version.shot_previs_version` con pin de
receta + `resource.shot_previs_resource`). Es el track que normalmente ARRANCA la
vida del shot: su publish resolve-or-crea toda la cadena editorial (library_id
requerido entonces) y su pin de receta es NULL hasta el primer `/publish/shot`.
Publisher: `POST /publish/shot-previs` (+ validate). Ledger: rama `shot_previs`
(16 tablas). El ejemplo singleShot publica en orden de produccion: previs ->
layout -> camera -> RECETA -> light (los pins cuentan la historia: los tres
primeros sin pin, light pinnea receta + camara).

**Cut en previs/layout** (`013_shot_track_cut.sql`, 2026-08-12): previs es donde
normalmente se define el PRIMER timing del shot, asi que las versiones de previs
y layout llevan `cut_in`/`cut_out` como COLUMNAS (misma convencion que la receta,
no JSONB). Semantica espejo del publish de receta: un cut explicito en
`/publish/shot-previs` o `/publish/shot-layout` REFRESCA el cut vigente de
`shot.shot`, y la version del track siempre CONGELA el cut vigente al publicar.
Camera/light NO llevan cut (siguen a la receta). En el flujo del ejemplo: 001
previs setea 1001-1096 (el shot ya tiene cut ANTES de la primera receta), 002
layout lo hereda como snapshot, 004 la receta lo re-confirma.

### 2.8 Links de composicion version->tracks (IMPLEMENTADO 2026-08-12,
###     migracion `014_shot_version_track_links.sql`)

El espejo shot-side de los composition bridges de assets
(variant_version_model_version_link etc.): 4 tablas link
`version.shot_variant_version_{previs|layout|camera|light}_version_link` que
registran QUE versiones de tracks se importaron para ARMAR una
shot_variant_version. Es el COMPLEMENTO de los pins de procedencia:

    track -> receta (pins 010-012): "este previs/layout/camera/light se hizo
                                     CONTRA esa receta"
    receta -> tracks (links 014):   "esta version del shot se ARMO CON estas
                                     versiones de tracks"

Se escriben en `/publish/shot` via el spec opcional `tracks` (sin
carry-forward ni defaults: solo lo declarado se linkea):

    "tracks": {"previs": "main",                       # nombre -> latest
               "layout": {"name": "main", "version": 2},  # version exacta
               "cameras": ["main", "cam2"]}            # N por track

Guards de misma variante; ON DELETE CASCADE desde la version del shot,
RESTRICT desde la version del track. Lectura:
`GET /shot-variant-versions/<id>/tracks`, `ShotClient.get_track_links`,
`ShotVersionView.tracks()`; el verify del cliente comprueba que cada entrada
declarada haya quedado linkeada.

### 2.9 Tracks futuros (fuera de alcance, mismo molde)

`shot.vfx`, `shot.matte` (matte painting), `shot.anim` (caches de animacion per-shot,
distinto de `motion` que es libreria de clips). Cada uno = par tabla + version + resource
con pin de procedencia, colgando de `shot.variant` igual que
camera/light/layout/previs. Se agregan como migraciones `NNN_shot_<track>.sql`
(011/012 son el template a copiar).

### 2.7 Diagrama de relaciones

Flechas solidas = FK NOT NULL; punteadas = FK opcional (NULL) o pin XOR.

```mermaid
flowchart TD
    subgraph EDITORIAL["Contexto editorial"]
        PROJECT["project.project"]
        EPISODE["episode.episode<br/>UNIQUE(project_id, name)"]
        SEQUENCE["sequence.sequence<br/>UNIQUE parcial: (episode_id, name) o (project_id, name)"]
        SHOT["shot.shot<br/>cut_in / cut_out (vigentes)<br/>UNIQUE parcial: (sequence_id, name) o (project_id, name)"]
    end
    LIBRARY["library.library"]

    PROJECT -->|"1..N"| EPISODE
    PROJECT -->|"1..N"| SEQUENCE
    EPISODE -.->|"0..1 episode_id"| SEQUENCE
    PROJECT -->|"1..N"| SHOT
    SEQUENCE -.->|"0..1 sequence_id"| SHOT
    LIBRARY -->|"library_id"| SHOT

    subgraph RECETA["Variante y receta"]
        VARIANT["shot.variant<br/>UNIQUE(shot_id, name)"]
        SVV["version.shot_variant_version<br/>UNIQUE(variant, version)<br/>cut_in / cut_out (snapshot)<br/>published_project + published_library"]
        ITEM["version.shot_variant_item<br/>UNIQUE(version, instance_name)"]
        ITEMLOOK["version.shot_variant_item_look<br/>UNIQUE(item, lookset)"]
    end
    SHOT -->|"1..N"| VARIANT
    VARIANT -->|"1..N"| SVV
    SVV -->|"1..N ON DELETE CASCADE"| ITEM
    ITEM -->|"0..N ON DELETE CASCADE"| ITEMLOOK

    subgraph TRACKS["Tracks (por variante)"]
        CAMERA["shot.camera<br/>UNIQUE(shot_variant_id, name)"]
        SCV["version.shot_camera_version<br/>UNIQUE(camera, version)"]
        LIGHT["shot.light<br/>UNIQUE(shot_variant_id, name)"]
        SLV["version.shot_light_version<br/>UNIQUE(light, version)"]
    end
    VARIANT -->|"0..N"| CAMERA
    CAMERA -->|"1..N"| SCV
    VARIANT -->|"0..N"| LIGHT
    LIGHT -->|"1..N"| SLV
    SCV -.->|"pin procedencia (SET NULL, misma variante)"| SVV
    SLV -.->|"pin receta"| SVV
    SLV -.->|"pin camara"| SCV

    subgraph MIEMBROS["Snapshots pinneados (tablas existentes)"]
        VV["version.variant_version (asset)"]
        AVV["version.assembly_variant_version (assembly)"]
        LVV["version.look_variant_version"]
        LRV["version.look_representation_version"]
    end
    ITEM -.->|"XOR variant_version_id"| VV
    ITEM -.->|"XOR member_assembly_variant_version_id"| AVV
    ITEMLOOK -->|"look_variant_version_id"| LVV
    ITEMLOOK -.->|"0..1 look_representation_version_id"| LRV

    subgraph RES["Resources"]
        RSV["resource.shot_variant_resource"]
        RSC["resource.shot_camera_resource"]
        RSL["resource.shot_light_resource"]
        R["resource.resource"]
    end
    SVV --> RSV --> R
    SCV --> RSC --> R
    SLV --> RSL --> R
```

---

## 3. Guards e indices

- Guards BEFORE INSERT `check_shot_*_project/library` en cada tabla `version.shot_*`
  (mismo molde que los ~26 existentes): publicar exige que el shot tenga library y
  que published_project coincida con `shot.shot.project_id`.
- Guards de consistencia de la cadena editorial: sequence.episode y shot.sequence
  deben pertenecer al mismo project que el hijo.
- Guard de consistencia de item-look (lookset pertenece al snapshot del pin) — copia
  del de assembly.
- Guards de pins de procedencia (camera/light apuntan a versiones de la MISMA variante).
- Indices FK en todas las columnas de join (patron seccion 11 del baseline).
- `shot.delete_shot_cascade(id)` + `validate_delete_shot_cascade(id)` espejo de asset.

---

## 4. API, publisher y ShotSummary (detalle de Fases 2-3)

### 4.1 Rutas del API

Mismo molde que las rutas existentes (blueprints sin url_prefix, path completo
`/asset-database/...`, helpers en `routes/_lookup.py` que aceptan nombre O id):

```
# contexto editorial
GET/POST /asset-database/episodes                GET /episodes/<id>
GET      /projects/<proj>/episodes[/<name>]
GET/POST /sequences                              GET /sequences/<id>
GET      /episodes/<ep>/sequences[/<name>]
GET      /projects/<proj>/sequences              -- incluye las sin episodio
GET/POST /shots                                  GET /shots/<id>
GET      /sequences/<sq>/shots[/<name>]
GET      /projects/<proj>/shots[/<name>]         -- <name> resuelve shots sin sequence

# variantes + trio de versiones (patron estandar)
GET /shots/<id>/variants[/<name>]
GET /shot-variants/<id>/versions | /versions/latest | /versions/<n>
GET /shot-variant-versions/<id>/composition      -- receta: items + looksets + resources

# tracks (por variante)
GET /shot-variants/<id>/cameras[/<name>]
GET /shot-cameras/<id>/versions | /versions/latest | /versions/<n>
GET /shot-variants/<id>/lights[/<name>]
GET /shot-lights/<id>/versions  | /versions/latest | /versions/<n>
```

Ademas: nuevos `resolve_episode/sequence/shot` en `_lookup.py`, y extender el ledger
`GET /libraries/<id>/published-versions` con las 3 tablas de version nuevas
(shot_variant / shot_camera / shot_light: el UNION ALL pasa de 11 a 14).

### 4.2 Publisher — publish de shot y publish por track

Tres pares POST `publish/validate` en `routes/publish.py` + `publish_service.py`
(body JSON = kwargs del servicio, dry_run soportado, mas verify/report en el cliente):

**`POST /publish/shot`** — el layout/receta. Flujo (espejo de publish_assembly):
1. Resolver contexto editorial: `project` requerido; `episode`/`sequence` opcionales.
   Resolucion sg_id > id > nombre, resolve-or-create en cadena (crear una sequence
   requiere project; el shot cuelga de sequence si vino, si no directo del project).
   Un publish no puede mover un shot de sequence/library (guard, como asset).
2. Resolver variant (default 'main') -> bump `shot_variant_version`. El snapshot copia
   `cut_in/cut_out` vigentes del shot (el payload puede traer override, que ademas
   actualiza el vigente).
3. `items` = receta COMPLETA, SIN carry-forward (igual que assembly). Cada item pinnea
   asset (`variant_version`) XOR assembly (`assembly_variant_version`) — se reutiliza
   la logica de `_resolve_assembly_item`/`_resolve_assembly_member` (fallback
   asset->assembly por nombre, pins por numero de version, omitir -> latest).
4. Looksets por item + resources de la version.

**`POST /publish/shot-camera` / `POST /publish/shot-light`** — publicacion de UN track
del shot. Como el shot "ya existe" como entidad pero lo que se publica es solo camera
o lighting, la resolucion es (patron publish_motion, que tampoco bumpea la variante):

1. El body lleva SIEMPRE el contexto completo: `project` (+ `episode`/`sequence` si
   aplican) + `shot` + `variant` (default 'main') + `name` del track (default 'main').
2. Resolve-or-create de la cadena editorial + variante (recomendado, coherente con
   motion que crea el asset si falta — abierto §6.6): permite publicar una camara de
   previz antes del primer publish de layout.
3. Se crea/resuelve `shot.camera`/`shot.light` por (variante, name) y se bumpea SOLO
   `shot_camera_version`/`shot_light_version`. La `shot_variant_version` NO se toca.
4. Pins de procedencia opcionales POR NUMERO de version (convencion de
   model_compatibility): `shot_variant_version` (contra que receta; omitir -> latest
   si existe, NULL si la variante aun no tiene versiones) y, para light,
   `camera`/`camera_version`. Guards de misma-variante en DB (§3).
5. Resources del track (`[{"path","type","data"}]`, como siempre).

Con esto la pregunta "¿como se publica para un track del shot?" queda: **el endpoint
distingue el track, el contexto editorial identifica el shot, la variante ancla el
track, y solo versiona la tabla del track** — la receta solo la versiona
`/publish/shot`.

### 4.3 ShotSummary (facade en client_database)

Espejo de `AssemblySummary` (lazy, read-only, nunca lanza NotFoundError):

```python
s = ShotSummary("sh0020", project="steamroller", sequence="sq010", episode="ep101")
s.cut                      # (cut_in, cut_out) vigentes del shot
s.variants                 # ["main", ...]
v = s.variant("main")
ver = v.version_at(3)      # o v.latest
ver.cut                    # snapshot del cut de ESA version
ver.items(lookset="default")   # -> ShotItemView: .instance_name, .variant_version,
                               #    .asset() / .assembly() cruza al summary del miembro
v.cameras                  # ["main", "witness01"]
v.camera("main").latest    # ShotTrackVersionView: .resources, .provenance (pin receta)
v.lights                   # idem; .camera_pin ademas de .provenance
# helpers pre-publish (patron AssetSummary, para armar paths ANTES de publicar):
s.next_shot_version("main"); s.next_camera_versions("main"); s.next_light_versions("main")
```

Soporte server-side: endpoint agregado `GET /summary/shot/<project>/<shot>?sequence=&episode=&variant=&version=`
(arbol completo en 1 llamada, como `GET /summary/<lib>/<asset>/<variant>`) +
`SummaryClient.get_shot_summary(...)`. Ademas `ShotClient`, `EpisodeClient`,
`SequenceClient`, tracks en `ResourceClient`, y los metodos
`publish_shot / publish_shot_camera / publish_shot_light` (+ `validate_*`,
`*_verify`, `*_report`) en `PublishClient`.

---

## 5. Plan de trabajo por fases

1. **Fase 0 — cerrar decisiones abiertas** (§6). Bloquea la migracion.
2. **Fase 1 — migracion `010_shot.sql`**: los 3 schemas nuevos completos
   (`episode.episode`, `sequence.sequence`, `shot.shot` + variant, versions, items,
   item_look, camera, light, resources, guards, indices, cascade delete). Idempotente,
   ASCII-only, append-only. + seed opcional de ejemplo. Nota: el rebuild-desde-cero
   documentado (`DROP SCHEMA ... CASCADE`) debe sumar `episode, sequence, shot`.
3. **Fase 2 — api_database**: repositorios (patron BaseRepository), rutas y publisher
   segun §4.1-4.2 (CRUD editorial + variantes + tracks, `publish_shot` /
   `publish_shot_camera` / `publish_shot_light` con sus validate, extension del ledger
   y de `_lookup.py`).
4. **Fase 3 — client_database**: clientes Episode/Sequence/Shot, soporte en
   PublishClient (publish/validate/verify/report de los 3 endpoints), facade
   `ShotSummary` + endpoint/cliente de summary, segun §4.3.
5. **Fase 4 — ejemplo end-to-end**: replicar un shot real (dojo + oliviaHightops +
   camara + lighting) al estilo de los ejemplos cube/singleAssembly; validar contra
   localhost:81.
6. **Fase 5 — tracks adicionales** (vfx/matte/anim) segun demanda de produccion.

---

## 6. Decisiones

### 6a. Decididas (2026-08-11)

| # | Pregunta | Decision |
|---|---|---|
| 6.1 | ¿Episode/Sequence como tablas o campos de texto? | **Tablas propias, cada una en su propio schema**: `episode.episode`, `sequence.sequence`, `shot.shot`. |
| 6.2 | ¿Shots sin episodio/secuencia? | **Ambos opcionales**: `sequence.episode_id NULL`, `shot.sequence_id NULL`; project NOT NULL en los tres niveles; identidad via indices UNIQUE parciales (§2.1). |
| 6.3 | ¿cut_in/cut_out como columnas o JSONB? | **Columnas propias en dos niveles**: vigente en `shot.shot`, snapshot al publicar en `version.shot_variant_version` (§2.2). fps/handles quedan en `data JSONB`. |
| 6.4 | ¿Camera/lighting del shot o de la variante? | **De la VARIANTE**: `shot.camera`/`shot.light` cuelgan de `shot.variant` (§2.4-2.5), y los tracks futuros tambien. |

### 6b. Abiertas (con recomendacion)

| # | Pregunta | Recomendacion |
|---|---|---|
| 6.5 | ¿`sg_id` en episode/sequence/shot? | **Si** — hoy sg_id existe solo en user/project/asset, pero estas tres entidades existen en ShotGrid y el cliente ya depende de shotgun_api3. |
| 6.6 | ¿Un publish de track (camera/light) hace resolve-or-create de la cadena editorial, o exige que el shot/variante ya existan? | **Resolve-or-create** (coherente con publish_motion, que crea el asset si falta): permite publicar camara de previz antes del primer layout. Alternativa estricta: 404 si el shot no existe. |
| 6.7 | ¿Lighting pinnea light rigs de assets (`light_variant_version`) desde el dia 1? | **No** — basta pin de procedencia + resources; agregar tabla link cuando haya caso de uso real. |
| 6.8 | ¿Looksets a nivel shot item desde el dia 1? | **Si** — lighting los necesita; y copiar el patron ahora es mas barato que migrarlo despues. |

---

Relacionado: `migrations/001_baseline.sql` (assembly, secciones 10-10b),
`migrations/009_nested_assembly_items.sql` (patron miembro XOR).
