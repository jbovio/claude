# AssetSummary — Object-Query API Guide

`AssetSummary` is the high-level, **read-only** navigation layer over the asset
database. Instead of calling the individual entity clients (`AssetClient`,
`VariantClient`, `ModelClient`, …) and wiring ids by hand, you start from an
asset **name plus its library** (names are only unique per library) and walk
down the tree with plain attribute access:

```python
from steamroller.tools.client import AssetSummary

asset = AssetSummary("rock", "steamroller")
version = asset.variant("default").model.version
print(version.label)              # "v003"
for r in version.resources():
    print(r.type, r.path)
```

Every accessor performs its HTTP call **lazily** — only the parts of the tree
you actually touch are fetched. This makes it ideal for tools, DCC integrations
and quick scripts. For publishing (writes) keep using `PublishClient`; for
bulk reads of a whole tree in one request see `SummaryClient`
(`GET /asset-database/summary/<library>/<asset>/<variant>`).

---

## 1. Setup

The facade reads the API endpoint from the `API_BASE_URL` environment variable
(default `http://localhost`), or you can pass it explicitly:

```powershell
# PowerShell
$env:API_BASE_URL = "http://10.100.0.43:82"   # DEV sandbox; production is :81
```

```python
from steamroller.tools.client import AssetSummary

asset = AssetSummary("rock", "steamroller")               # uses API_BASE_URL
asset = AssetSummary("rock", "steamroller", base_url="http://10.100.0.43:82")  # explicit
```

`AssetSummary(name, library)` takes two mandatory arguments — the asset and the
library it lives in — and **both accept a name (str) or an id (int)**. It never
raises when the asset is missing — check `asset.exists` first:

```python
asset = AssetSummary("rock", "steamroller")
if not asset.exists:
    print("Asset 'rock' not found.")
    return
```

---

## 2. The tree at a glance

An asset branches into **MODEL** and **LOOK** at the *variant* level (the old
`step` level is gone). Each branch has its own version track:

```
AssetSummary(name, library)
    variant(name) ─ VariantSummary
        version_at(n)        → VariantVersionView   (variant_version + resources)
        model                → ModelSummary
            version              → ModelVersionView  (model_version track)
            representations()    → [ModelRepresentationSummary]   (hero/proxy)
                version          → VersionView       (representation_model_version)
                lods()           → [LodSummary]      (grouped from the version's
                                    resources by resource.data['lod'])
        looks                → [LookSummary]         (named: default/red/…)
            version              → VersionView       (look_version track)
            look_variants()      → [LookVariantSummary]   (default/red/blue)
                version          → VersionView       (look_variant_version)
                representations()→ [LookRepresentationSummary]  (hero/proxy/card)
                    version      → VersionView       (look_representation_version)
                    textures()   → [TextureSummary]
                        version  → VersionView       (texture_version)
```

Two rules that make the whole API predictable:

- **Every version object** exposes `.id`, `.version` (the number), `.status`,
  `.label` (`"v003"`) and `.resources()` — the last one hits the correct
  version↔resource junction endpoint for that track.
- **Missing things return `None` (or `[]`)** instead of raising. A variant
  that doesn't exist → `None`; a branch with no published versions →
  `.version` is `None`. Always guard with `if x is not None`.

---

## 3. Asset level

```python
asset = AssetSummary("rock", "steamroller")

asset.exists            # bool — asset found by name?
asset.id                # int | None
asset.raw               # the underlying Asset dataclass
asset.type              # AssetType | None      (e.g. "prop", "character")
asset.library           # Library | None        (id, name, root_path, description)
asset.projects          # [Project]             (all projects using this asset; asset.asset_project)
asset.variants          # [VariantSummary]
asset.variant("default")# VariantSummary | None (lookup by name)
```

Example — print asset identity:

```python
asset = AssetSummary("rock", "steamroller")
print(f"variants: {[v.name for v in asset.variants]}")

lib = asset.library
if lib:
    print(f"library: {lib.name} at {lib.root_path}")

for p in asset.projects:
    print(f"used by project: {p.name}")
```

---

## 4. Variant level

```python
variant = asset.variant("default")     # VariantSummary | None

variant.name                # "default"
variant.all_versions()      # [VariantVersionView]  (every variant_version)
variant.version             # VariantVersionView | None  (LATEST)
variant.version_at(2)       # VariantVersionView | None  (version by NUMBER, v002)
variant.version_at(None)    # same as .version (latest)

variant.model               # ModelSummary | None   (the single model branch)
variant.looks               # [LookSummary]         (all named looks)
variant.look("default")     # LookSummary | None    (look by name)
```

### 4.1 Which representation branches exist?

`representations()` answers "what does this variant have?" without you probing
each branch by hand:

```python
vv = variant.version                    # a VariantVersionView

vv.representations()                    # {"model": ModelSummary, "look": [LookSummary]}
                                        # only branches that exist are included
list(vv.representations())              # ["model", "look"]

vv.representations("model")             # [ModelRepresentationSummary]  hero/proxy/…
vv.representations("look")              # [LookRepresentationSummary]   hero/proxy/card/…
```

The same method exists on `VariantSummary` itself; the version view delegates
to it (branches hang off the variant, not the version).

### 4.2 Composition — what a variant version pinned

Each `variant_version` is a **carry-forward snapshot**: at publish time it
pins exactly one `model_version` and the `look_version`(s) that were current.
`composition()` gives you that snapshot — this is what changes when you pin an
older variant version:

```python
vv = variant.version_at(2)             # pin v002 (or None → latest)
comp = vv.composition()
# {"model_version": VersionView | None, "look_versions": [VersionView, ...]}

mv = comp["model_version"]
if mv:
    print(f"pinned model: {mv.label}")
    for r in mv.resources():
        print(" ", r.type, r.path)

for lkv in comp["look_versions"]:
    print(f"pinned look version: {lkv.label}")
```

> **Latest vs pinned.** `variant.model.version` is always the *latest*
> model version. `vv.composition()["model_version"]` is the model version
> *this specific release* shipped with. Use composition whenever you resolve
> an older/pinned variant version.

---

## 5. MODEL branch

```python
model = variant.model                  # ModelSummary | None

model.versions()                       # [ModelVersionView]
model.version                          # ModelVersionView | None  (latest)
model.version_at(2)                    # ModelVersionView | None  (by number)

model.representations()                # [ModelRepresentationSummary]  hero/proxy/…
model.representation("hero")           # ModelRepresentationSummary | None
model.representation("hero", type="geo")   # optionally disambiguate by type
```

### 5.1 Representations and LODs

A `ModelRepresentationSummary` (hero/proxy) has its own version track. LODs
are **not** their own entity anymore: a LOD is the group of the representation
version's resources sharing the same `resource.data['lod']` marker. Resources
without a `lod` key (e.g. the payload) live at representation level:

```python
for rep in model.representations():
    rv = rep.version                             # latest representation version
    print(f"{rep.name} [type={rep.type}] {rv.label if rv else '(no versions)'}")

    # representation-level resources (no data['lod']), e.g. the payload
    if rv:
        for r in rv.resources():
            if not (r.data and "lod" in r.data):
                print(f"  [{r.type}] {r.path}")

    # LODs grouped by data['lod']
    for lod in sorted(rep.lods(), key=lambda l: l.name):
        print(f"  lod {lod.name}:")
        for r in lod.resources():
            print(f"    [{r.type}] {r.path}")

# or grab one LOD directly:
lod0 = model.representation("hero").lod(0)       # LodSummary | None
```

### 5.2 Model version composition

A `ModelVersionView` knows which representation versions (hero vX, proxy vY)
it was composed of at publish time:

```python
mv = model.version_at(2)
for rep_ver in mv.composition():                 # [ComposedRepresentationVersion]
    print(rep_ver.name, rep_ver.type, rep_ver.label)   # "hero v002"
    for r in rep_ver.resources():
        print(" ", r.path)
```

---

## 6. LOOK branch

Looks are named branches of the variant (the main look is 1:1 with the variant
and named after it; extra looks like `red`, `damaged`, … can exist). The look
branch is four levels deep, each with its own version track:

```
look → look_variant → look_representation → texture
```

```python
look = variant.look(variant.name)      # the main look (named after the variant)

look.versions()                        # [VersionView]
look.version                           # VersionView | None  (latest look_version)
look.version_at(2)                     # VersionView | None  (by number)

look.look_variants()                   # [LookVariantSummary]  default/red/blue
look.look_variant("default")           # LookVariantSummary | None

lvar = look.look_variant("default")
lvar.version                           # latest look_variant_version
lvar.representations()                 # [LookRepresentationSummary]  hero/proxy/card
lvar.representation("hero")            # LookRepresentationSummary | None

lrep = lvar.representation("hero")
lrep.version                           # latest look_representation_version
lrep.textures()                        # [TextureSummary]
lrep.texture("diffuse")                # TextureSummary | None
lrep.texture("diffuse", type="exr")    # disambiguate by type

tex = lrep.texture("diffuse")
tex.version                            # latest texture_version
tex.version_at(2)                      # texture_version by number
```

### 6.1 Version-scoped walk (composition chain)

Like the model branch, each look-level version is a carry-forward snapshot of
the level below. To see **exactly what a pinned variant version shipped**,
walk *down the composition chain* instead of reading latest versions:

```python
vv = variant.version_at(2)                       # the pinned release
look = variant.look(variant.name)

for lkv in vv.composition()["look_versions"]:            # look_versions pinned by vv
    print(f"look_version {lkv.label}")

    for lvar_ver in look.composition_of(lkv.raw.id):     # look_variant_versions
        print(f"  look_variant {lvar_ver.label}")        # "default v003"

        for lrep_ver in lvar_ver.composition():          # look_representation_versions
            print(f"    representation {lrep_ver.label}") # "hero v002"

            for tex_ver in lrep_ver.composition():        # texture_versions
                print(f"      texture {tex_ver.label}")   # "diffuse v005"
                for r in tex_ver.resources():
                    print(f"        {r.path}")
```

Composition accessors, level by level:

| From | Call | Returns |
|---|---|---|
| `VariantVersionView` | `.composition()` | `{"model_version", "look_versions"}` |
| `LookSummary` | `.composition()` | look_variant_versions of the **latest** look_version |
| `LookSummary` | `.composition_of(look_version_id)` | look_variant_versions of a **specific** look_version |
| `ComposedLookVariantVersion` | `.composition()` | its look_representation_versions |
| `LookVariantSummary` | `.composition()` | same, for the **latest** look_variant_version |
| `ComposedLookRepresentationVersion` | `.composition()` | its texture_versions |
| `LookRepresentationSummary` | `.composition()` | same, for the **latest** look_representation_version |
| `ModelVersionView` | `.composition()` | its representation_model_versions |

---

## 7. Compatibility queries

Compatibility is a **direct link between concrete versions**:
`model_version ↔ look_version` and `look_version ↔ texture_version`. Each link
row's status is `'compatible'` or `'incompatible'`; a pair that was never
declared reads as `'unknown'`. Publishing seeds the links and carries them
forward (a model publish with `compatible_with_previous=False` inherits them
forced to incompatible).

Each query is a single HTTP call returning annotated version objects with a
`.compatibility` property and a ready-made `.label`
(`"red v002 [compatible]"`):

```python
model = variant.model
mv = model.version

# From the model side: which look_versions can I load with this model_version?
for clv in mv.compatible_looks():                     # [CompatibleLookVersion]
    print(clv.look_name, clv.version, clv.compatibility)

mv.compatible_looks(only_compatible=True)             # keep 'compatible' only

# From the look side (latest look_version by default, or pass a version number):
look = variant.look("default")
look.compatible_models()                              # [CompatibleModelVersion]
look.compatible_models(version=2)                     # against look v002
look.compatible_textures(only_compatible=True)        # [CompatibleTextureVersion]

# From a texture (against its latest version, or a given texture version number):
tex = lrep.texture("diffuse")
tex.compatible_looks()                                # [CompatibleLookVersion]
```

Example — pick the newest look that is safe to load with the current model:

```python
mv = variant.model.version
compatible = mv.compatible_looks(only_compatible=True)
best = max(compatible, key=lambda c: c.version, default=None)
if best:
    print(f"load {best.look_name} {best.label}")
    paths = [r.path for r in best.resources()]
```

> Declaring/flipping compatibility pairs is a **write** and lives outside this
> facade — use `CompatibilityClient`, e.g.
> `CompatibilityClient.from_env().link_model_look([1, 2, 5], look_version.id)`.

---

## 8. Next-version helpers (building publish paths)

When you need to know what version number a publish **will get** — e.g. to
build the target file path before anything exists — use the `next_*` helpers.
Every level that doesn't exist yet defaults to `1`, so they are safe to call
on brand-new assets:

```python
asset = AssetSummary("rock", "steamroller")

# Single number: next variant_version
asset.next_variant_version("default")           # e.g. 4  (or 1 if new)

# The whole MODEL publish path:
asset.next_model_versions("default", representation_name="hero")
# {"variant": 4, "model": 3, "representation": 5}

# The whole LOOK publish path:
asset.next_look_versions("default",
                         look_variant_name="default",
                         representation_name="default")
# {"variant": 4, "look": 2, "look_variant": 2,
#  "look_representation": 3, "texture": 1}

# Per-texture next versions (textures don't bump the variant):
asset.next_texture_versions("default", textures=["diffuse", "normal"])
# {"diffuse": 6, "normal": 3}

# Omit `textures` to DISCOVER every existing texture under the representation:
asset.next_texture_versions("default")
# {"diffuse": 6, "normal": 3, "roughness": 2}
```

`next_texture_versions` also accepts the `publish_textures` payload as-is
(a list of `{"texture_name": ..., "texture_type": ...}` dicts).

Any summary node with a `.version` accessor also has `.next_version` directly:

```python
variant.model.next_version          # latest + 1, or 1 if no versions yet
```

---

## 9. Resources

`resources()` on any version returns `Resource` objects:

| Field | Type | Notes |
|---|---|---|
| `id` | int | |
| `uuid` | str | |
| `path` | str | filesystem/storage path |
| `type` | str \| None | e.g. `"payload"`, `"texture"` |
| `data` | dict \| None | free-form metadata, e.g. `{"lod": 0}` |
| `created_at` / `updated_at` | str \| None | |
| `created_by` / `modified_by` | int \| None | |

```python
for r in variant.model.version.resources():
    print(f"[{r.type}] {r.path}  data={r.data}")
```

---

## 10. Complete example

A trimmed version of
[examples/test/example_asset_summary.py](../examples/test/example_asset_summary.py)
(see also the focused one-topic scripts in
[examples/asset_summary/](../examples/asset_summary/)):

```python
from steamroller.tools.client import AssetSummary

ASSET_NAME, VARIANT_NAME, LIBRARY = "rock", "default", "steamroller"

asset = AssetSummary(ASSET_NAME, LIBRARY)
if not asset.exists:
    raise SystemExit(f"Asset '{ASSET_NAME}' not found.")

variant = asset.variant(VARIANT_NAME)
if variant is None:
    raise SystemExit(f"No variant '{VARIANT_NAME}'.")

# Latest release and what it pinned
vv = variant.version
print(f"latest release: {vv.label}")

comp = vv.composition()
mv = comp["model_version"]
print(f"  model: {mv.label if mv else '(none)'}")
for lkv in comp["look_versions"]:
    print(f"  look:  {lkv.label}")

# Model branch: hero representation, LOD paths
model = variant.model
hero = model.representation("hero") if model else None
if hero:
    for lod in sorted(hero.lods(), key=lambda l: l.name):
        print(f"lod {lod.name}: {[r.path for r in lod.resources()]}")

# Look branch: every texture of the default look_variant's hero representation
look = variant.look(variant.name)
if look:
    lvar = look.look_variant("default")
    lrep = lvar.representation("hero") if lvar else None
    if lrep:
        for tex in lrep.textures():
            tv = tex.version
            print(f"texture {tex.name} {tv.label if tv else '(unpublished)'}")

# Compatibility: looks safe to use with the latest model
if model and model.version:
    for clv in model.version.compatible_looks(only_compatible=True):
        print(f"compatible look: {clv.label}")
```

---

## 11. Tips & gotchas

- **Read-only.** Nothing in `AssetSummary` writes. Publishing goes through
  `PublishClient`; compatibility declarations through `CompatibilityClient`.
- **Guard for `None`.** Lookups by name (`variant()`, `look()`,
  `representation()`, `texture()`) and `.version` return `None` when missing;
  list accessors return `[]`. Nothing raises `NotFoundError` at this layer.
- **Lazy = one HTTP call per accessor.** Great for targeted queries; for
  dumping a whole variant tree in one request prefer `SummaryClient`
  (`GET /asset-database/summary/<library>/<asset>/<variant>`). Cache intermediate nodes
  in local variables inside loops instead of re-navigating from the top.
- **`version_at(None)` = latest.** Handy for scripts with an optional
  "pin a version" config value.
- **Latest vs pinned.** Branch accessors (`variant.model.version`,
  `look.version`, …) always resolve to the *latest*. To reproduce what a
  specific release shipped, start from `variant.version_at(n).composition()`
  and walk the composition chain (section 6.1).
- **LODs are resource groups**, keyed by `resource.data['lod']` on the model
  representation version's resources — there is no LOD table.
- **`representations()` is extensible.** New branches (rig, anim, …) will show
  up automatically in the branch dict as they land; iterate the dict keys
  rather than hard-coding `["model", "look"]` if you want future-proof code.
