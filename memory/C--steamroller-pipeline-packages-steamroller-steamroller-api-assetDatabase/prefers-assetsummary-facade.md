---
name: prefers-assetsummary-facade
description: "AssetSummary facade for publish/navigation examples; raw entity clients for FAST read-only structure queries (examples/query/)"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: dd13f938-c128-44c7-8924-35b07783e82d
---

When updating client_database examples that browse an asset tree, the user wants
an **`AssetSummary` Active-Record facade**, NOT the example wiring up the
per-entity clients (AssetClient/ModelClient/LookClient/…) directly. He rejected an
example rewrite that instantiated raw clients and said "continua con el dataclass
para AssetSummary".

**Why:** examples should read as a clean object-query (`asset.variant("default").model.representations()`),
hiding the HTTP/client plumbing.

**How to apply:** `AssetSummary` lives at
`client_database/9.9.99_dev/python/steamroller/tools/client/asset_summary.py`
(exported from the client `__init__`). It wraps the entity clients and navigates the
model/look schema: `AssetSummary(name)` → `.variant(name)` → `.version_at(n)`,
`.model` → `.representations()` (hero/proxy) → `.lods()`, `.looks` → `.textures()`.
Every version is a `VersionView` with `.label` + `.resources()`. Branches hang off
the VARIANT (not a step). See [[step-layer-migration]].

**UPDATE 2026-06-26 — important nuance:** the facade is for the PUBLISH/navigation
path and is SLOW for plain queries (lazy HTTP per accessor, properties re-fetch, it
resolves `latest_version` at every level → N+1 round-trips). For fast read-only
"what representations exist" queries the user now wants the RAW entity clients used
directly, no facade. First such example:
`client_database/9.9.99_dev/examples/query/get_representations_fast.py` — steps:
`get_asset_by_name` → `get_variants_by_asset` → per variant `get_model_by_variant` +
`model_rep.get_by_model`, and `get_looks_by_variant` → `look_var.get_by_look` →
`look_rep.get_by_look_variant`. No version resolution. The real fix discussed (not
yet built) is a server-side AGGREGATE endpoint that returns the whole representation
tree in one SQL/JOIN call. So: facade = publish/examples that navigate+publish; raw
clients (or future aggregate route) = fast queries under `examples/query/`.
