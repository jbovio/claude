# Texture maps, texture sets (materials) and bindings

How the look branch stores its shading and how it is published, since
migration `021_texture_set_version.sql`.

## Model

```
representation.look_representation            (hero / proxy / card ...)
├─ representation.texture                     a TEXTURE MAP (body_diffuse): all its UDIM tiles
│    └─ version.texture_version               + resource.texture_resource  (one file per tile,
│                                               its udim in resource.data {"udim": N})
├─ representation.texture_set                 THE version stream of the shading (body, hair ...)
│    └─ version.texture_set_version           + resource.texture_set_resource  (the material
│         │                                     file(s) of the version: body.mtlx ...)
│         └─ version.texture_set_version_texture_link  the texture maps it uses (exact versions)
└─ version.binding_version                    ONE track per representation
     │                                        + resource.binding_resource
     └─ version.binding_version_texture_set_link       the texture set versions it assigns

version.look_representation_version.binding_version_id   the binding a look version pins
```

There is no `material` entity: a material is a FILE of a texture set version
(a resource of type `material`, named after the file). A version may hold
several material files.

What a look version resolves to (same hierarchy as the USD references):

```
variant_version → look_version → look_variant_version → look_representation_version
    → binding_version → texture_set_version (material files) → texture_version (maps)
Asset Variant USD → Looks USD → Look variant USD → Binding USD → material files → texture maps
```

Rules:

| Rule | Detail |
|---|---|
| Texture map | Identity is `(look_representation, name)`. It holds ALL its UDIM tiles and they are versioned together: adding or changing one tile versions up the whole map. `type` (albedo / roughness ...) is a plain attribute. |
| UDIM | Lives on the file: `resource.data.udim` of each resource of a `texture_version`. A file without one is a non-UDIM texture. |
| Texture set | The version stream of the shading (`body`, `hair`). A new name starts at v1. Each `texture_set_version` holds its material file(s) and pins the maps those files use. |
| Material | One resource of a `texture_set_version` (type `material`), named after the file. The texture set version IS the material's version. |
| Maps are not owned by a set | A texture set version pins any maps of its look_representation; the same map may be used by several texture sets, even at different versions. |
| Pins are immutable | A `texture_set_version` never changes the map versions it pins; a `binding_version` never changes the texture set versions it pins. |
| Every publish is a look version | A shading publish always creates a `variant_version`, `look_version`, `look_variant_version` and a `binding_version` per published representation. Maps and texture sets are versioned only when sent. |
| Names | Texture map and texture set names: only `a-z`, `0-9`, `_`. |
| Paths | Relative, starting with the library `root_path`, forward slashes. The leading slash is optional: under `root_path` `/assets`, `assets/x.usd` and `/assets/x.usd` are the same file. |
| Releases before 017 | Their `look_representation_version` has no binding; they keep reading textures from `version.look_representation_texture_link`. |

## Disk layout

The database stores whatever path the publisher sends; the convention is:

```
<library root>/assets/<asset>/<variant>/<asset>_<variant>_v###.usd                        asset variant
<library root>/assets/<asset>/<variant>/looks/looks_v###.usd                              looks
<library root>/assets/<asset>/<variant>/looks/<look_variant>/look_<look_variant>_v###.usd look variant
.../looks/<look_variant>/<rep>/materials/binding_v###.usd                                 binding
.../looks/<look_variant>/<rep>/materials/<texture set>/v###/<material file>               texture set version
.../looks/<look_variant>/<rep>/textures/<map>/v###/<map>.<udim>.<ext>                     texture map
```

A version of a map is one folder with every tile, so a material file references
it with one `<UDIM>` pattern: `../../../textures/body_diffuse/v004/body_diffuse.<UDIM>.exr`.

## Publishing: `POST /asset-database/publish/shading`

One call = one publish session = one transaction (complete or nothing).
`/publish/shading/validate` runs the real publish and rolls it back: same
errors, same response shape plus `dry_run: true`.

```json
{
  "project_id": 1, "user_id": 4, "asset_name": "rockA", "library_id": 1,
  "variant_name": "default", "look_variant_name": "default",
  "variant_resources":      [{"path": "<root>/assets/rockA/default/rockA_default_v005.usd", "type": "look"}],
  "look_resources":         [{"path": "<root>/assets/rockA/default/looks/looks_v003.usd", "type": "look"}],
  "look_variant_resources": [{"path": "<root>/assets/rockA/default/looks/default/look_default_v003.usd", "type": "look_variant"}],
  "representations": [{
    "representation_name": "default", "representation_type": "hero",
    "textures": [
      {"texture_name": "body_diffuse", "texture_type": "albedo", "resources": [
        {"path": ".../hero/textures/body_diffuse/v002/body_diffuse.1001.exr"},
        {"path": ".../hero/textures/body_diffuse/v002/body_diffuse.1002.exr"}]}
    ],
    "texture_sets": [
      {"texture_set_name": "body",
       "resources": [{"path": ".../hero/materials/body/v002/body.mtlx", "type": "material"}],
       "textures": [{"texture_name": "body_diffuse"}, {"texture_name": "shared_noise"}]}
    ],
    "binding_resources": [{"path": ".../hero/materials/binding_v002.usd", "type": "binding"}],
    "binding_texture_sets": [{"texture_set_name": "body"}, {"texture_set_name": "hair"}]
  }]
}
```

Always required: the three look files and, per representation entry,
`binding_resources`. Everything else is sent only when it changed.

- **`textures`** — the maps that are new or changed. Send every tile of the new version. `udim` per file is optional (read from `<name>.<udim>.<ext>`).
- **`texture_sets`** — the texture sets that are new or changed. `resources` are the material file(s) of the new version. `textures` are the maps those files reference: at the given `version`, else the version published in this call, else the latest. Omitted → the maps of the set's previous version; `[]` → none.
- **`binding_texture_sets`** — the texture sets the binding assigns: at the given `version`, else the one published in this call, else the latest. Omitted → the texture sets of the previous binding plus the ones published now.
- **`model_compatibility`** — required for the first look_version of a variant that has model versions. Later look versions inherit the previous one's compatibility unless it is declared again.
- The asset and the variant must exist (publish the model first).

Typical sessions:

| The artist... | Send |
|---|---|
| publishes the look for the first time | maps + texture sets + binding |
| changes a tile of a map | that map (all its tiles) + the texture set whose material points at it + binding |
| tweaks a material parameter | that texture set (the new material file) + binding |
| only reassigns materials | binding only |
| adds a texture set | the new texture set (+ its new maps) + binding listing every texture set |

Every new `texture_version` is compatibility-linked to the look_version of the
session.

### Look-only publish

`POST /asset-database/publish/look` and `/publish/looks` publish new look files
with NO new shading: each representation keeps the binding it already has
(the latest, or `binding_version: N`).

## Queries

| Endpoint | Returns |
|---|---|
| `GET /libraries/<library>/assets/<asset>/texture-sets[?variant=&look_variant=&representation_type=&look_variant_version=N]` | Per representation: its `binding` (version, file, the texture set versions it pins), `textures` (every map, one entry per file with its udim, version and path) and `texture_sets` (each at its latest version: material files, every version number, `bound_version`, and the maps that version pins with pinned vs latest, `is_outdated`). With `look_variant_version=N`: what that look version resolves to. Client: `AssetTextureSets`. |
| `GET /libraries/<library>/assets/<asset>/shading[?variant=&look_variant=&look_variant_version=N]` | Everything a tool needs before a `publish_shading`, in ONE call: the payload above read at one look version (the latest by default) plus every next version number (`next` for variant / look / look_variant; `next_versions` per representation for the binding, each map and each texture set). Client: `LookShading.fetch()`. |
| `POST /textures/lookup` `{paths: [...]}` | The lookup below for many files in one call (read-only) → `{results: [...]}` in the same order. Client: `TextureClient.check_paths()`. |
| `GET /textures/lookup?path=` | Is this file registered as a texture? Its map, udim, version (`is_latest`), representation and asset, or `found: false`. Used to tell "reused" from "new". Client: `TextureClient.check_path()`. |
| `GET /texture-sets/<id>/textures[?version=N]` · `/look-representations/<id>/texture-sets/<name>/textures` | A texture set version with its material files and the maps it pins (pinned / latest / `is_outdated`). |
| `GET /look-representation-versions/<id>/composition` | What a look version of a representation resolves to: binding, texture set versions, maps (one row per texture set + map). |
| `GET /binding-versions/<id>/composition` · `/texture-set-versions/<id>/composition` | What a binding / a texture set version pins. |
| `GET /look-representations/<id>/textures[/<name>]` · `/texture-sets[/<name>]` · `/binding-versions[/latest\|/<n>]` · `/texture-sets/<id>/versions[/latest\|/<n>]` | The plain lists. |
| `GET /{texture,texture-set,binding}-versions/<id>/resources` | Files of a version. |

All paths are under `/asset-database`.

## Python client

```python
from steamroller.tools.client import PublishClient, LookShading, TextureClient

# what is published today + the versions that come next
info = LookShading.fetch("rockA", "steamroller", "default", "default")
hero = info.representation("hero")
hero.texture_set_names                 # ["body", "hair"]
body = hero.texture_set("body")
body.version, body.path                # 4, ".../materials/body/v004/body.mtlx"
body.materials                         # every material file of the version (.name .path)
body.maps                              # the maps it pins: TextureMap (.name .version .tiles)
body.textures                          # the same, one TextureTile per file (.name .udim .version .path)
hero.next_version("body_diffuse")      # next version of the MAP
hero.next_texture_set_version("body")  # next version of the texture set
hero.next_binding_version

# is a file new or reused?
TextureClient.from_env().check_path(path, "steamroller", asset="rockA", variant="default",
                                    look_variant="default", representation_type="hero")["status"]
# "published" (reused) | "new_version" | "new_texture"

# one publish session
PublishClient.from_env().publish_shading(
    representations, variant_resources=[...], look_resources=[...], look_variant_resources=[...],
    project_id=1, user_id=4, asset_name="rockA", library_id=1,
    variant_name="default", look_variant_name="default")
```

Worked example: `database_examples/.../replicate_cube_publishes` (steps 004,
006, 010, 012, 015, 016, 017, 019) and the read examples in its `querys/`
folder (`get_texture_sets.py`, `get_texture_set.py`,
`get_texture_set_binding_textures.py`, `nu_texture_set_example.py`).

## Migrations

| File | When |
|---|---|
| `migrations/017_material_texture_set.sql` | Material / texture set / binding tables (the material was the version stream). |
| `migrations/019_look_release_pins.sql` | Superseded by 020 (kept in the chain for history). |
| `migrations/020_texture_map.sql` | Texture = map (all tiles together), udim on the file, maps not owned by a set, look versions read through their binding. |
| `migrations/_support_021/021_precheck.sql` | Read-only. What 021 moves and the rows that would make it abort. |
| `migrations/021_texture_set_version.sql` | The texture set becomes the versioned entity: `material_version` → `texture_set_version`, the material files become its resources, the pins move with it, `representation.material` is dropped. Apply together with this API. |
| `migrations/_support_021/021_rollback.sql` | Undo of 021. Do NOT run it after 021 unless you want it removed. |
| `migrations/_support_017/018_texture_set_required.sql` | Obsolete since 020 (`texture.texture_set_id` is no longer used): do not apply. |
