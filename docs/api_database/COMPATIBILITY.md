# Version compatibility (model ↔ look ↔ texture)

A system to answer: **which versions work together?** A look depends on the
model's "contract" (UVs, topology, mesh/material naming) and textures depend on
the look they were made for. When any of that changes, previous versions of the
other branch stop working — and this system records it.

---

## 1. Data model: direct links

Compatibility is a set of **direct relations between concrete versions**, one
row per pair, in two tables:

| Table | Relation |
|---|---|
| `version.model_version_look_version_compatibility` | model_version ↔ look_version |
| `version.look_version_texture_version_compatibility` | look_version ↔ texture_version |

(When the **rig** branch lands, its model ↔ rig twin table will be added —
see section 7 for the agreed design.)

Every row carries a `compatible BOOLEAN` (the asserted verdict), and the whole
read rule is:

| State (API) | Storage | Meaning | Who writes it |
|---|---|---|---|
| `compatible` | row with `compatible = true` | someone asserted the pair WORKS | a normal publish, or a manual declaration |
| `incompatible` | row with `compatible = false` | someone asserted the pair does NOT work | a breaking publish, or a manual declaration |
| `unknown` | no row | nobody asserted anything about the pair | — |

The API always exposes the three strings; the boolean is storage only.

There are no derived rules and no counters: **the table is the single source of
truth**. It is distinct from the composition `_link` tables (those record *what
was published together*; these record *which combinations are valid*).

---

## 2. How links are written when publishing

Compatibility is **DECLARED at publish time** — the publisher states which
versions it worked with (the DCC scene knows exactly what was loaded). There
is no automatic seeding: what is not declared stays `unknown`.

Two mechanisms per publish:

1. **The declaration lists** (REQUIRED): `model_compatibility` on a look
   publish, `look_compatibility` on a texture publish — linked as
   `compatible`. Omittable only when there is nothing to declare against
   (the branch has no versions yet). Over the wire they are version NUMBERS;
   the Python client also accepts version OBJECTS (dataclasses, AssetSummary
   views, raw dicts) mixed with ints and resolves the numbers — and rejects
   an object of the wrong branch early:

   ```python
   client.publish_looks(..., model_compatibility=[variant.model.version])
   client.publish_shading(..., model_compatibility=[variant.model.version])
   ```
2. **Inheritance from the previous version** (`compatible_with_previous`,
   OPT-IN tri-value): `None` (default) inherits nothing; `True` copies the
   previous version's links with their verdicts; `False` copies them FORCED
   to `incompatible` (an explicit break declaration).

### MODEL publish (`publish_model` / `publish_models`)

A model declares nothing (looks declare against models); it only decides the
inheritance:

```python
from steamroller.tools.client import PublishClient
client = PublishClient.from_env()

# Default (no flag): the new model_version starts with NO look links ->
# every look reads 'unknown' until it republishes declaring this model.
client.publish_models(representations, project_id=1, user_id=1,
                      asset_name="rockA", variant_name="default",
                      variant_resources=[...], model_resources=[...])

# Contract kept — opt in to inheritance:
client.publish_models(representations, ..., compatible_with_previous=True)
# -> inherits the previous model_version's look links (with their verdicts).

# Contract BREAK — explicit veto:
client.publish_models(representations, ..., compatible_with_previous=False)
# -> the same links are inherited FORCED to 'incompatible'.
```

### LOOK publish (`publish_look` / `publish_looks`)

```python
client.publish_looks(representations, ..., look_variant_name="default",
                     model_compatibility=[3],       # REQUIRED: built with model v003
                     variant_resources=[...], look_resources=[...],
                     look_variant_resources=[...])
# -> the new look_version links as 'compatible' to model v003 — and ONLY to
#    what the list declares. Unknown version numbers -> 400.
#    compatible_with_previous (None/True/False) optionally inherits the
#    previous look_version's model + texture links on top; the declared list
#    wins over the copy.
```

### SHADING publish (`publish_shading`: texture maps, texture sets, binding)

> Texture maps are published by a shading session, which ALWAYS creates a new
> look_version; see [MATERIALS_AND_TEXTURES.md](MATERIALS_AND_TEXTURES.md).

```python
client.publish_shading(REPS, variant_resources=[...], look_resources=[...],
                       look_variant_resources=[...], project_id=1, user_id=1,
                       asset_name="rockA", library_id=1, variant_name="default",
                       look_variant_name="default")
# -> every new texture_version links as 'compatible' to the look_version the
#    session creates. That look_version inherits the links of the previous one
#    (as with compatible_with_previous=True) unless model_compatibility is
#    declared; it is REQUIRED for the first look_version of a variant.
```

> **Important nuance**: publishing new textures does NOT change the
> look↔model relation. If a look ended up `incompatible` with the new model,
> redoing its textures does not fix that — republishing the look (or a manual
> link) does.

---

## 3. Compatibility cases

### Case 1 — normal life (everything declared, everything compatible)

```
publish model v1
publish look v1      model_compatibility=[1]   -> (m1↔l1: compatible)
publish textures t1  look_compatibility=[1]    -> (l1↔t1: compatible)
```

### Case 2 — model update without a break (opt-in inheritance)

```
model v1 ── look v1 ── publish model v2 with compatible_with_previous=True
m2 inherits (m2↔l1: compatible)      → look v1 works with BOTH models

(without the flag, m2 starts unlinked → look v1 reads 'unknown' against it)
```

### Case 3 — contract break

```
model v1 ── look v1, look v2 ── publish model v3 with compatible_with_previous=False
m3 inherits:  (m3↔l1: INCOMPATIBLE), (m3↔l2: INCOMPATIBLE)

republish look v1 declaring the new model, inheriting the rest:
  model_compatibility=[3]:            (m3↔l1.2: compatible)   -- declared; wins
  compatible_with_previous=True:      (m1↔l1.2: compatible)   -- what l1 had
                                      (+ its texture links)
  result: look v1.2 works with m1 AND m3

look v2 (not republished): still INCOMPATIBLE with m3, compatible with m1
```

The same look_version can be compatible with models from different
"generations" — declare both: `model_compatibility=[1, 3]`.

### Case 4 — orphan look (published before any model)

```
look v1 (no model -> model_compatibility omitted) ── later model v1
l1 has no link to m1 → unknown     (m1 inherits nothing: it has no previous version)
```

### Case 5 — manual re-link after a break

```
model v3 (False) → looks incompatible
a TD verifies they actually work → link_model_look(m3, [l1, l2])   (upsert)
→ the pairs flip from 'incompatible' to 'compatible' WITHOUT republishing
```

### Case 6 — look breaking with its own textures

```
publish look v2 with model_compatibility=[3] + compatible_with_previous=False
→ compatible with model v3 only; old models and textures INCOMPATIBLE

publish_shading with new texture maps (creates look v3)
→ new textures 'compatible' with look v3   (repaired)
```

---

## 4. Manual relations (`CompatibilityClient` / REST)

For everything publishes don't cover: declaring extra pairs, flipping a
declared `incompatible` after verifying it, vetoing a pair, or removing a row.

### With the Python client

Every argument accepts a version OBJECT (dataclass / AssetSummary view / raw
dict) or a plain int **ID** — prefer objects; note that here a plain int is an
id, not a version number (unlike the publish `*_compatibility` lists).

```python
from steamroller.tools.client import CompatibilityClient
compat = CompatibilityClient.from_env()

# "this look works with these model versions" (cross product, UPSERT)
models = [m for m in variant.model.versions() if m.version in (1, 2, 5)]
compat.link_model_look(models, look.version)

# Flip a declared-incompatible pair after verifying it (same method):
compat.link_model_look(mv, lv)

# Veto a pair ("I tested this pair and it blows up"):
compat.link_model_look(mv, lv, status="incompatible")

# Textures, same mechanics:
compat.link_look_texture(lv, [tv1, tv2])
compat.link_look_texture(lv, tv, status="incompatible")

# Remove a row -> the pair goes back to 'unknown':
compat.unlink_model_look(mv, lv)
compat.unlink_look_texture(lv, tv)

# Plain ids still work everywhere:
compat.link_model_look([1, 2, 5], look_version_id)
```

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

Both POSTs accept one id or a list on either side (the cross product is linked)
and UPSERT: if the pair exists, its `status` is updated.

---

## 5. How to query

### With `AssetSummary` (navigation facade)

```python
from steamroller.tools.client import AssetSummary
variant = AssetSummary("rockA").variant("default")

# from the model side: which looks can I load with this model_version?
mv = variant.model.version                       # latest (or versions()[n])
for clv in mv.compatible_looks():
    print(clv.look_name, clv.label, clv.compatibility)
    #     'default'      default v003 [compatible] | [incompatible] | [unknown]

# from the look side: which models / textures fit this look?
look = variant.look("default")
look.compatible_models()          # against the latest look_version (or version=N)
look.compatible_textures()
```

### Raw REST

```
GET /asset-database/model-versions/<id>/compatible-looks
GET /asset-database/look-versions/<id>/compatible-models
GET /asset-database/look-versions/<id>/compatible-textures
GET /asset-database/texture-versions/<id>/compatible-looks
```

Each one returns EVERY version of the other branch under the same variant,
annotated with `compatibility: compatible | incompatible | unknown` — ideal for
rendering a matrix in a UI.

### In `/summary`

`GET /asset-database/summary/<asset>/<variant>` annotates every look with
`compatibility_with_model`, computed against the model_version the tree shows
(works in latest mode and pinned mode via `?variant_version=N`).

---

## 6. Runnable examples (client_database)

In `examples/replicate_rock_publishes/` (run with `run_all.py`, all honour
`--dry-run`):

| Step | What it demonstrates |
|---|---|
| `001`–`007` | normal cycle: model + looks + textures, everything `compatible` |
| `008_publish_model_no_compability` | model with `compatible_with_previous=False` → prints every look `incompatible` |
| `009_publish_look_default_no_texture_compability` | look with `False` → latest model `compatible`, older models and textures `incompatible` |
| `010_publish_textures_default` | a shading session with new texture maps → linked `compatible` to the look_version it creates (old ones stay `incompatible`) |

Others:

- `examples/asset_summary/get_compatibility.py` — the three read queries.
- `examples/test/example_asset_summary.py` — the `print_compatibility` section.
- `examples/replicate_rock_publishes/generate_mockup_assets.py` — bulk mock
  data covering 5 scenarios (`all_compatible`, `non_breaking_update`,
  `breaking_change`, `look_before_model`, `manual_relink`), spread across
  libraries and projects.

---

## 7. Planned: the rig branch (design agreed, not implemented)

When the rig branch lands (step-layer phase 2), it gets its own link table —
`version.model_version_rig_version_compatibility` — and rig publishes seed and
inherit links exactly like looks do.

The important decision, already agreed: on a MODEL publish, look and rig
compatibility are **separate parameters**, because a contract change can break
one branch without touching the other:

| Model change | Breaks looks? | Breaks rigs? |
|---|---|---|
| Redo UVs | **yes** | no |
| Rename materials | **yes** | no |
| Change topology / vertex count | probably | **yes** |
| Change hierarchy / reference joints | no | **yes** |
| Move vertices (same everything) | no | no |

A single flag would force a UV-only change to declare every rig incompatible —
a false negative. The agreed shape is a global default plus per-branch
overrides (`None` = use the global):

```python
client.publish_models(
    representations, ...,
    compatible_with_previous=True,          # global default for ALL branches
    looks_compatible_with_previous=False,   # override: UV redo -> breaks looks
    rigs_compatible_with_previous=None,     # None = use the global -> rigs intact
)
```

Backwards compatible: today's `compatible_with_previous=False` keeps working
and will mean "break with every branch" — the conservative reading. The same
recipe applies to the look publish if its two relations (models, textures)
ever need separate flags.

---

## 8. Schema (migrations)

- `003_compatibility_links.sql` — creates the two link tables, backfills from
  the previous group system (002) and from the composition snapshots, then
  drops the group columns.
- `004_compatibility_status.sql` — adds `status`
  (`compatible`/`incompatible`, CHECK) to both tables; existing rows stay
  `compatible`.
- `005_compatibility_bool.sql` — replaces `status` with `compatible BOOLEAN`
  (verdict by construction; the tri-state strings live only at the API layer).

Both apply with `python run_migrations.py` from `core_database/`
(plus a container rebuild: `core_database` is copied into the image).
