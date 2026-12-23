# Usage guide: version compatibility (model ↔ look ↔ texture)

Practical guide based on [`COMPATIBILITY.md`](COMPATIBILITY.md) and the
runnable examples in `client_database/9.9.99_dev/examples/`. It answers the
question "does this version work with that other one?" for the two
relations that exist today: `model_version ↔ look_version` and
`look_version ↔ texture_version`.

---

## 1. The concept in one sentence

Every version pair has a state, computed like this:

| State (API) | What's in the table | Who wrote it |
|---|---|---|
| `compatible` | row with `compatible = true` | a normal publish, or a manual declaration |
| `incompatible` | row with `compatible = false` | a contract-breaking publish, or a manual declaration |
| `unknown` | no row | nobody asserted anything about the pair |

There are no derived rules and no counters: the table IS the single source
of truth. Nothing is declared automatically — if it wasn't declared, it's
`unknown`.

---

## 2. What happens when publishing (the normal flow)

### 2.1 Publishing a model — declares nothing, only decides inheritance

```python
from steamroller.tools.client import PublishClient
client = PublishClient.from_env()

# Normal case: the new model_version is born with NO links to looks.
# Every existing look reads it as 'unknown' until it republishes
# declaring this model.
client.publish_models(representations, project_id=1, user_id=1,
                      asset_name="rockA", variant_name="default",
                      variant_resources=[...], model_resources=[...])
```

`compatible_with_previous` (tri-value, opt-in) decides what happens to the
looks that already hung off the previous model:

```python
# Kept the contract (same UVs/topology/naming) -> inherits the previous
# model_version's links WITH their same verdict:
client.publish_models(representations, ..., compatible_with_previous=True)

# Broke the contract -> inherits the same links but FORCED to incompatible
# (an explicit break declaration):
client.publish_models(representations, ..., compatible_with_previous=False)
```

See the real example: [`008_publish_model_no_compability.py`](../../client_database/9.9.99_dev/examples/replicate_rock_publishes/008_publish_model_no_compability.py)
— publishes with `False` and then queries `get_compatible_looks()` to
confirm that EVERY look ends up `incompatible`.

### 2.2 Publishing a look — DECLARES which model it was built with

```python
client.publish_looks(representations, ..., look_variant_name="default",
                     model_compatibility=[3],   # REQUIRED: built with model v003
                     variant_resources=[...], look_resources=[...],
                     look_variant_resources=[...])
```

- `model_compatibility` is **required** unless the branch has no model
  versions yet. It accepts version numbers, or a mix with objects
  (dataclass, `AssetSummary` view, raw dict) — the client resolves them. An
  unknown number → 400.
- `compatible_with_previous` (None/True/False) optionally copies over the
  previous look_version's model + texture links on top; what's declared in
  the list **wins** over the copy.

See the real example: [`009_publish_look_default_no_texture_compability.py`](../../client_database/9.9.99_dev/examples/replicate_rock_publishes/009_publish_look_default_no_texture_compability.py)
— republishes the look with `compatible_with_previous=False` and
`model_compatibility=[latest model]`: the result is compatible ONLY with
the declared model; the old models and textures end up `incompatible`.

### 2.3 Publishing textures — they belong to the look version of their session

```python
client.publish_shading(REPS, variant_resources=[...], look_resources=[...],
                       look_variant_resources=[...], project_id=1, user_id=1,
                       asset_name="rockA", library_id=1, variant_name="default",
                       look_variant_name="default")
```

- Texture maps are published by a shading session (`publish_shading`), which
  always creates a new look_version: the new textures are linked `compatible`
  to it. See `MATERIALS_AND_TEXTURES.md`.
- **Important**: publishing new textures does NOT touch the look↔model
  relation. If a look ended up `incompatible` with the new model, redoing
  its textures doesn't fix that — you need to republish the look or make a
  manual link.

See the real example: [`010_publish_textures_default.py`](../../client_database/9.9.99_dev/examples/replicate_rock_publishes/010_publish_textures_default.py)
— publishes new textures declaring `look_compatibility=[current look]`; the
new textures end up `compatible`, the old ones stay `incompatible` (because
step 009 had forced them).

---

## 3. Reference cases (to understand the effect of each combination)

| Case | Sequence | Result |
|---|---|---|
| 1. Normal life | model v1 → look v1 (`model_compatibility=[1]`) → textures t1 (`look_compatibility=[1]`) | everything `compatible` |
| 2. Update without a break | model v2 with `compatible_with_previous=True` | look v1 works with BOTH m1 and m2 |
| 3. Contract break | model v3 with `compatible_with_previous=False`, then look v1.2 republishes with `model_compatibility=[3]` + `compatible_with_previous=True` | look v1.2 works with BOTH m1 and m3; look v2 (not republished) still works only with m1 |
| 4. Orphan look | look published before any model exists | stays `unknown` until declared |
| 5. Manual re-link | a TD verifies a broken pair actually works | `link_model_look(m3, [l1, l2])` (upsert) → flips from `incompatible` to `compatible` without republishing |
| 6. Look breaking with its own textures | look v2 breaks (`compatible_with_previous=False`) → new textures are then published with `look_compatibility=[2]` | repaired: new textures `compatible`, old ones `incompatible` |

---

## 4. Manual management (`CompatibilityClient`)

For everything the publish doesn't cover: declaring extra pairs, flipping a
declared-`incompatible` pair after verifying it by hand, vetoing a pair, or
removing a row.

```python
from steamroller.tools.client import CompatibilityClient
compat = CompatibilityClient.from_env()

# "this look works with these model versions" (cross product, UPSERT)
models = [m for m in variant.model.versions() if m.version in (1, 2, 5)]
compat.link_model_look(models, look.version)

# Flip a declared-incompatible pair after verifying it (same method):
compat.link_model_look(mv, lv)

# Veto a pair ("I tested this combination and it blows up"):
compat.link_model_look(mv, lv, status="incompatible")

# Textures, same mechanics:
compat.link_look_texture(lv, [tv1, tv2])
compat.link_look_texture(lv, tv, status="incompatible")

# Remove a row -> the pair goes back to 'unknown':
compat.unlink_model_look(mv, lv)
compat.unlink_look_texture(lv, tv)

# Plain ids still work too:
compat.link_model_look([1, 2, 5], look_version_id)
```

**Watch the convention difference**: in `publish_*`, the
`model_compatibility` / `look_compatibility` lists are VERSION NUMBERS.
Here, in `CompatibilityClient`, a plain int is an **ID**, not a version
number — that's why it's best to always pass version objects when you can.

### Raw REST

```
POST /asset-database/compatibility/model-look
    {"look_version_id": 3, "model_version_ids": [1, 2, 5]}                # compatible (default)
    {"model_version_id": 7, "look_version_id": 3, "status": "incompatible"}

DELETE /asset-database/compatibility/model-look/<model_version_id>/<look_version_id>

POST /asset-database/compatibility/look-texture
    {"look_version_id": 3, "texture_version_ids": [10, 11]}

DELETE /asset-database/compatibility/look-texture/<look_version_id>/<texture_version_id>
```

Both POSTs accept one id or a list on either side (the cross product gets
linked) and are UPSERT.

---

## 5. How to query compatibility

### 5.1 With `AssetSummary` (the recommended facade)

```python
from steamroller.tools.client import AssetSummary
variant = AssetSummary("rockA").variant("default")

# From the model side: which looks can I load with this model_version?
mv = variant.model.version                       # latest (or versions()[n])
for clv in mv.compatible_looks():
    print(clv.look_name, clv.label, clv.compatibility)
    #     'default'      default v003 [compatible] | [incompatible] | [unknown]

# only the compatible ones:
mv.compatible_looks(only_compatible=True)

# From the look side: which models / textures fit?
look = variant.look("default")
look.compatible_models()
look.compatible_textures()

# From the texture side: which looks fit?
texture.compatible_looks(version=TEXTURE_VERSION, only_compatible=True)
```

Full runnable examples:
- [`get_compatibility_model.py`](../../client_database/9.9.99_dev/examples/asset_summary/get_compatibility_model.py)
- [`get_compatibility_look.py`](../../client_database/9.9.99_dev/examples/asset_summary/get_compatibility_look.py)
- [`get_compatibility_texture.py`](../../client_database/9.9.99_dev/examples/asset_summary/get_compatibility_texture.py)

### 5.2 Raw REST

```
GET /asset-database/model-versions/<id>/compatible-looks
GET /asset-database/look-versions/<id>/compatible-models
GET /asset-database/look-versions/<id>/compatible-textures
GET /asset-database/texture-versions/<id>/compatible-looks
```

Each one returns EVERY version of the other branch under the same variant,
annotated with `compatibility: compatible | incompatible | unknown` — ideal
for rendering a matrix in a UI.

### 5.3 Inside `/summary`

`GET /asset-database/summary/<asset>/<variant>` annotates every look with
`compatibility_with_model`, computed against the model_version the tree
shows (works in both "latest" mode and pinned mode via
`?variant_version=N`).

---

## 6. Quick recipe (checklist for a TD)

1. **Publishing a new model:**
   - Kept the contract? → do nothing, or `compatible_with_previous=True`.
   - Broke it? → `compatible_with_previous=False` (existing looks end up
     `incompatible` until they republish).

2. **Publishing a new look:**
   - always declare `model_compatibility=[...]` with the model versions it
     was built against.
   - if this is repairing a previous break, add
     `compatible_with_previous=True` to keep the old texture links that
     still apply, or `False` if you also need to break with the old
     textures.

3. **Publishing new textures:**
   - always declare `look_compatibility=[...]`.
   - remember: this does NOT repair the look↔model relation.

4. **A pair got mis-declared, or you need to declare an extra one without
   republishing?** → `CompatibilityClient.link_model_look(...)` /
   `link_look_texture(...)` (UPSERT), or `unlink_*` to go back to
   `unknown`.

5. **Want to see the state of everything?** → the `AssetSummary` facade
   (`compatible_looks()` / `compatible_models()` / `compatible_textures()`)
   or the `compatible-*` REST endpoints to render a full matrix.

---

## 7. Planned: the rig branch (designed, not implemented)

When the rig branch lands it will get its own link table
(`model_version_rig_version_compatibility`), and its publishes will seed and
inherit exactly like looks do. The already-agreed decision: on a model
publish, look and rig compatibility will be **separate parameters**
(`looks_compatible_with_previous`, `rigs_compatible_with_previous`), because
a contract change can break one branch without touching the other (e.g.
redoing UVs breaks looks but not rigs; changing topology breaks rigs but not
necessarily looks). See section 7 of `COMPATIBILITY.md` for the full detail.

---

## 8. Where to look in the code

- Full design document: [`COMPATIBILITY.md`](COMPATIBILITY.md)
- Manual client: `client_database/9.9.99_dev/python/steamroller/tools/client/compatibility_client.py`
- Storage repos: `api_database/database_GunicornDocker/core_database/repositories/version/model_look_compatibility_repo.py`
  and `look_texture_compatibility_repo.py`
- Full example cycle (with verification at each step):
  `client_database/9.9.99_dev/examples/replicate_rock_publishes/` (run with
  `run_all.py`, all of them support `--dry-run`)
