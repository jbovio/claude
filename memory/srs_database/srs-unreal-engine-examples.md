---
name: srs-unreal-engine-examples
description: Ejemplos de publish para assets .fbx/Unreal Engine en database_examples/.../examples/UnrealEngine_examples/ (sintético + posterPillar real)
metadata: 
  node_type: memory
  type: project
  modified: 2026-08-26T17:03:41.729Z
  originSessionId: 9746042b-10ac-4b93-b0aa-1b6d0cf367ce
---

Carpeta `database_examples/9.9.99_dev/python/steamroller/tools/examples/UnrealEngine_examples/`
(renombrada 2026-08-26 desde `ue_publish_fbx`) — ejemplos de publish para
assets fuente **Unreal Engine** (.fbx + .png por canal), a diferencia de los
demás ejemplos que son USD. Ver [[srs-client-database-library]] para el
patrón general de publish_models/publish_looks/publish_textures.

**Raíz** (`001_publish_hero_model.py`/`002_publish_look.py`/`003_publish_texture.py`
+ `run_all.py`): escenario SINTÉTICO mínimo, asset `ueHeroProp`, library
`steamroller` — hero model (.fbx) + look anchor + 1 textura base color.
Publicado y verificado (VERIFY: PASS) contra la API local durante la sesión
en que se creó.

**`posterPillar/`** (mismo patrón, 2 niveles bajo `examples/` como `lv_assets/<asset>/`):
réplica REAL de `D:\Nextcloud\Pipeline\assets\posterPillar\` (library
`pipeline`, id 6, root_path `Nextcloud/pipeline` = `D:\Nextcloud\Pipeline`;
PROJECT_ID=9 "Olivia", mismo proyecto que usa [[lv-assets-publish-examples]]).
Fuente real: `default/model/hero/v001/lods/SM_prop_poster_pillar_with_posters.FBX`
(un solo fbx, sin proxy/card) + `default/looks/default/hero/textures/v001/`
con 8 PNGs de 3 materiales UE (`MI_<material>_<channel>_<slot>.png`):
Bricks_Trim_A (slot 2: BaseColor+Normal), Poster_Posters (slot 0:
BaseColor+EmissiveColor+Normal), Poster_Stand (slot 1: igual). Sin
material/binding en disco — el look_representation "hero" del paso 002 no
lleva `representation_resources`, solo ancla las texturas del 003. Cada
canal (BaseColor/Normal/EmissiveColor) es una fila `texture` separada
(mismo patrón que oliviaHightops: texture_type = hero/proxy, NO el canal —
el canal va en `resource.type`). `posterPillar_summary.py` (AssetSummary
facade) incluido para volcar el árbol publicado. Publicado y verificado
end-to-end (VERIFY: PASS en los 3 pasos) 2026-08-26; asset creado con id
nuevo (variant v2 tras 001+002, model v1, look v1, 8 texture v1).

**Bugs reales encontrados y corregidos durante la creación** (aplican a
cualquier script nuevo con este patrón):
1. Trampa dry-run ya documentada en [[lv-assets-publish-examples]]:
   `asset.variant(VARIANT)` es `None` en asset nuevo / dry run — SIEMPRE
   guardar con `_variant = asset.variant(V); x = _variant.algo if _variant else None`
   antes de encadenar `.model`/`.look(...)`.
2. `PublishClient.publish_textures(...)` tiene DOS modos: posicional
   `textures=[...]` (UN look_representation, representation_name/type van en
   `shared`) vs keyword `representations=[...]` (batch, cada entry con su
   propio representation_name/type + textures). Pasar la lista de
   representations POSICIONAL la bindea a `textures` por error y el server
   tira `500: null value in column "name" of relation "texture"` (constraint
   NOT NULL, no hay fila huérfana que limpiar — el INSERT nunca completa).
   SIEMPRE usar `client.publish_textures(representations=REPS, ...)` cuando
   se arma el payload como lista de representaciones.
