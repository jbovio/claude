# SEQUENCE track — design

Estado: IMPLEMENTADO 2026-08-13 (migracion `015_sequence.sql` aplicada,
imagen Docker rebuildeada, ejemplo `singleSequence` verificado end-to-end
contra localhost:81 — deja ep101/sq020 como data de ejemplo en la sandbox).

La entidad `sequence.sequence` existe desde `010_shot.sql` pero solo como nodo
EDITORIAL (CRUD + resolve-or-create dentro de publish_shot). Este track le da a
la secuencia lo mismo que tiene el shot: variantes, versiones publicadas
(receta), tracks por disciplina y links de composicion. Todo es el molde de
SHOT_DESIGN.md aplicado un nivel mas arriba — las diferencias reales se listan
en la seccion 5.

## 1. Concepto

Una secuencia publica contenido PROPIO, compartido por sus shots:

* la RECETA — que assets/assemblies forman la secuencia (el set master, los
  personajes recurrentes): `version.sequence_variant_item`, pin de
  variant_version (asset) XOR member_assembly_variant_version (assembly),
  exactamente igual que el shot. SIN carry-forward: cada version es receta
  completa.
* CAMERAS — N camaras nombradas por variante (`sh0010_cam`, `sh0020_cam`,
  `sh0020_mirror_cam`, ...): camaras que forman parte de la secuencia. La
  convencion de nombres `sh####_cam` es de produccion; la DB no la impone.
* LIGHT — lighting master de secuencia (N rigs nombrados por variante), con
  pins opcionales de receta y de camara.
* LAYOUT — set dressing / armado compartido de la secuencia.
* PREVIS — previs de secuencia; suele llegar PRIMERO (crea la cadena editorial
  y no tiene receta que pinnear).

La distincion clave es la misma del shot: la receta versiona QUE hay en la
secuencia; los tracks versionan los ARCHIVOS del departamento sin bumpear la
receta.

### 1.1 Flujo por departamento (contexto de produccion, 2026-08-13)

* PREVIS normalmente NO usa assets de la DB: crean volumenes y geometrias
  temporales que viajan dentro del .usd del previs (resources del track) y
  nunca tocan la receta. Por eso el publish de previs no exige receta y su
  pin queda NULL mientras no exista (ejemplo 001).
* LAYOUT ya importa assets EXISTENTES de la base — al publicar, eso se
  registra como ITEMS: el exporter dispara DOS publishes complementarios,
  (1) /publish/sequence-layout con los archivos del departamento y
  (2) /publish/sequence con la receta (los items importados) declarando la
  layout version en el spec `tracks`. Queda el registro en ambas
  direcciones: receta -> "armada CON layout vN" (link) y la siguiente
  layout -> "hecha CONTRA receta vM" (pin).
* Que previs no use assets es un comun denominador, NO una regla: un previs
  que importa assets publicados registra su receta igual que layout (la
  receta no distingue quien la origino).

## 2. Esquema (`015_sequence.sql`, una sola migracion consolidada)

### 2.1 library en la secuencia

`sequence.sequence` gana `library_id` NULLABLE (FK RESTRICT a library.library).
Nullable porque publish_shot / publish_shot_previs hacen resolve-or-create de
secuencias sin library y eso debe seguir funcionando. Publicar SI exige
library: el guard de `sequence_variant_version` compara
`s.library_id = NEW.published_library_id`, que con library_id NULL nunca es
TRUE — publicar una secuencia sin library falla con el mensaje del guard.
El publish de secuencia setea library_id al resolver-o-crear (requerido si la
secuencia es nueva o aun no lo tiene).

### 2.2 Variantes y versiones (espejo exacto de shot, SIN cut)

```
sequence.sequence            (editorial, ya existe; + library_id nullable)
|- sequence.variant          UNIQUE(sequence_id, name)
   |- version.sequence_variant_version   UNIQUE(variant, version)
   |    published_project_id / published_library_id NOT NULL (snapshots)
   |    SIN cut_in/cut_out — el timing vive en los shots
   |    |- resource.sequence_variant_resource
   |    |- version.sequence_variant_item        LA RECETA (asset XOR assembly)
   |    |- version.sequence_variant_item_look   looksets (solo miembros asset)
   |- sequence.camera   UNIQUE(variant, name) -> version.sequence_camera_version
   |- sequence.light    UNIQUE(variant, name) -> version.sequence_light_version
   |- sequence.layout   UNIQUE(variant, name) -> version.sequence_layout_version
   |- sequence.previs   UNIQUE(variant, name) -> version.sequence_previs_version
```

Cada track version lleva pin opcional de procedencia
`sequence_variant_version_id` (misma variante, ON DELETE SET NULL);
`sequence_light_version` ademas pinnea opcionalmente
`sequence_camera_version_id` (misma variante). Cada track tiene su junction
`resource.sequence_<track>_resource`.

Cut: la SECUENCIA no lleva cut propio, pero cada CAMARA cubre un RANGO del
timeline de la secuencia (migracion `016_sequence_camera_cut.sql`,
2026-08-13, misma decision que 013: columnas, no JSONB, "porque es
informacion relevante"): `sequence.camera.cut_in/cut_out` = rango VIGENTE
(mutable, editable via PUT /sequence-cameras/<id>) y
`sequence_camera_version.cut_in/cut_out` = SNAPSHOT congelado al publicar.
Valores explicitos en /publish/sequence-camera refrescan el vigente; la
version siempre congela el vigente. Previs es quien define esos rangos
primero (sh0010_cam 1000-1100, sh0020_cam 1101-1200, ...) y son la semilla
del cut editorial de los shots. Light/layout/previs NO llevan cut.

### 2.3 Links de composicion (molde de 014, dia 1)

4 tablas `version.sequence_variant_version_{previs,layout,camera,light}_version_link`:
la receta fue ARMADA CON estos track versions (complemento de los pins, que
dicen contra que receta se hizo el track). Se escriben solo desde el spec
opcional `tracks` de /publish/sequence — sin carry-forward, sin defaults.
Guards de misma variante; CASCADE desde la version de receta, RESTRICT desde
el track version.

### 2.4 Guards y cascade

* published_project/library BEFORE INSERT en los 5 tipos de version (equality
  via variant -> sequence).
* pins de procedencia: misma variante (camera/light/layout/previs; light
  tambien para su pin de camara).
* looksets: mismo guard de consistencia que shot (el look elegido pertenece al
  snapshot pinneado por el item; solo miembros asset).
* `sequence.delete_sequence_cascade(id)` / `validate_delete_sequence_cascade`:
  borran variantes/versiones/items/tracks/links/resources y la secuencia.
  NO tocan shots: una secuencia con shots NO se puede borrar (FK RESTRICT
  desde shot.shot — proteccion deliberada; validate reporta shot_count y
  can_delete=false). Borrar un asset/assembly pinneado por una receta de
  secuencia falla por FK — misma proteccion que shot/assembly.

## 3. API (Fase 2)

Espejo de las rutas de shot, montado en `sequences.py` (variantes/versiones)
siguiendo el patron de `shots.py`:

```
# variantes
GET/POST /asset-database/sequences/<id>/variants
GET      /asset-database/sequence-variants/<id>
# trio estandar de versiones
GET      /asset-database/sequence-variants/<id>/versions
GET      /asset-database/sequence-variant-versions/<id>   (+ items + resources)
GET      /asset-database/sequence-variant-versions/<id>/tracks   (links 014-style)
# tracks por variante (lista + versiones), uno por track:
GET      /asset-database/sequence-variants/<id>/cameras|lights|layouts|previses
```

`_lookup.py` gana los resolve de variante de secuencia. El ledger admin pasa
de 16 a 21 ramas (sequence recipe + camera/light/layout/previs).

## 4. Publisher (Fase 3) y client (Fase 4)

* `/publish/sequence` (+ `/validate`): resolve-or-create project -> episode?
  -> sequence (library_id requerido si nueva o sin library) -> variant ->
  NUEVA sequence_variant_version con receta COMPLETA (mismos item specs que
  assembly/shot, reusa `_resolve_assembly_item`), `sequence_resources`
  obligatorios, spec opcional `tracks` que escribe los links (nombre ->
  latest, {name, version} exacta, N por track).
* `/publish/sequence-camera|-light|-layout|-previs` (+ `/validate`): patron
  motion — no bumpean la receta; pin de receta default=latest (ninguno si no
  hay); light acepta pin opcional de camara (camera_name [+ camera_version] /
  camera_version_id); `*_resources` obligatorios.
* client_database: `SequenceClient` extendido (variantes/versiones/tracks),
  `PublishClient.publish_sequence*` + validates + verifies (el verify
  comprueba tambien los links), facade `SequenceSummary` espejo de
  ShotSummary (items reusan `AssemblyItemView`).
* Ejemplo `database_examples/.../singleSequence/` en ORDEN DE PRODUCCION
  (reordenado 2026-08-17, pedido del usuario: la receta y sus tracks salen
  del MISMO archivo de trabajo de layout): 001 previs (crea la cadena, pin
  NULL) -> 002 RECETA (items + link al previs, lo unico que la precede) ->
  002.1 layout -> 002.2 cameras (sh0010/sh0020/sh0030, cada una con su
  rango) -> 002.3 light — todos los tracks de la sesion pinnean la receta
  recien publicada. Paths rooteados en library.root_path.

## 5. Diferencias reales con el track SHOT (todo lo demas es molde)

1. La entidad editorial YA EXISTE — la migracion no crea schema nuevo ni
   entidad, solo agrega library_id (nullable, ver 2.1; shot.shot lo tiene
   NOT NULL porque nacio con el).
2. SIN cut: ni en la entidad, ni en la version de receta, ni en los tracks.
   Si un dia hace falta un rango, va en data JSONB.
3. delete cascade NO baja a los shots (RESTRICT deliberado); el validate
   reporta shots y can_delete=false si hay.
4. El resto de publish_shot que es especifico de shot (refresco de cut
   vigente, snapshot de cut) simplemente no existe en publish_sequence.

## 6. Decisiones (cerradas 2026-08-13)

* Receta pinnea asset XOR assembly, igual que shot. Pin de shot_variant_version
  (la secuencia como "edit" de sus shots) DIFERIDO — seria tercera rama del
  XOR, mismo patron si se pide.
* Camera track SI dia 1 (pedido explicito: sh0010_cam, sh0020_cam,
  sh0020_mirror_cam como camaras de la secuencia). Trazabilidad
  sequence_camera_version -> shot_camera_version de origen DIFERIDA (seria FK
  opcional en migracion futura).
* library_id nullable + guard al publicar (no NOT NULL: no romper el
  resolve-or-create de publish_shot ni exigir backfill de filas editoriales).
* Sin cut en secuencia.
* Links de composicion dia 1 (el molde de 014 ya esta aprendido).
