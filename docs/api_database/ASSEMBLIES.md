# Assemblies: from the layout USD to the Asset Library and back into a DCC

An **assembly** is a set: a layout USD that places published assets (or other
assemblies) with a transform and a named look per instance, plus its **recipe**
in the database. This guide follows one assembly through the whole stack and
lists the rules each step enforces. Related: `PERMISSIONS.md` (ops),
`MATERIALS_AND_TEXTURES.md` (what an asset's look is), the asset_library
README (the browser side), `database_examples/.../primitive_assembly*/`
(runnable examples).

## 1. The model

```
assembly.assembly            "primitiveSet02"        (library steamroller; name unique in the library,
│                                                     shared with the assets: see 3.2)
├─ assembly.assembly_project the projects that see it (Asset Library "Projects")
├─ assembly.variant          "red" / "green" / "blue" (one layout each)
│  └─ version.assembly_variant_version   v001, v002 ...  (published_project / published_library)
│     ├─ resource.assembly_variant_resource   the layout .usd, its .glb / .png / light previews
│     └─ version.assembly_variant_item        THE RECIPE: one row per instance (complete, no carry-forward)
│        │  variant_version_id                 an ASSET member: the pinned snapshot
│        │  member_assembly_variant_version_id a NESTED set: the pinned assembly version
│        │  instance_name, data.transform
│        └─ version.assembly_variant_item_look  per (item, lookset): look_variant_version
│                                               (+ look_representation_version: hero / proxy ...)
└─ assembly.motion → version.assembly_motion_version   an animation track of the set
```

| In the layout USD | In the database |
|---|---|
| the file `<set>/<variant>/<set>_<variant>_vNNN.usd` | an `assembly_variant_version` vNNN + its resources |
| each instance `def "<asset>_<variant>_NNN"` referencing `<asset>_<variant>_v007.usd` | an item pinning that asset's variant_version 7 (model / rig derive from that snapshot) |
| an instance referencing another set's layout | a nested item pinning that assembly_variant_version |
| the `lookset` variantSet on the default prim | item_look rows: per instance and lookset, the look and representation |
| the instance's `data` metadata (stamped by Maya, section 6) | the member's identity, a check only: the referenced file wins |

A nested set keeps its own looks: the parent records no lookset for it (the
API refuses one), and a DCC shows it with its own default lookset.

## 2. Publishing

There is no artist publish tool for assemblies yet: they are published from
the `database_examples` scripts (`primitive_assembly/`, `primitive_assembly02/`,
shared steps in `examples/_assembly_layout.py`), which:

1. validate the target (`POST /publish/assembly/validate`): the assembly, its
   variant and the NEXT version number, which names the layout file to publish;
2. read the items FROM the layout (`steamroller.tools.maya_usd.utils.items_from_file`),
   never by hand: pins, transforms, every lookset;
3. check them against the layout (`assert_items_match_file`, 3.1) and stop on
   any mismatch;
4. publish in ONE call (`POST /publish/assembly`, one transaction): assembly →
   variant → version → resources → items → looksets;
5. verify (`PublishClient.publish_assembly_verify`) and print the recipe
   resolved under each lookset.

A step whose previous version is already published and has no newer layout
does nothing, so `run_all.py` can be re-run. A layout is written in Maya with
`maya_usd.export.export_stage` (one file holds every lookset: exporting
another lookset of the same layout adds it; a different layout is refused),
or, for the examples, by `Steamroller_code/database_files/make_primitive_assembly.py`.

### 2.1 Reserving a name

A tool that creates an assembly before its first publish (e.g. a DCC's
"new assembly") reserves the name with an EMPTY assembly row; the publish
tools themselves are written outside this repo.

In one call: `POST /assemblies/get-or-create` (`AssemblyClient.get_or_create`)
returns the assembly of that name, or reserves it when it is missing, after
checking that no asset has the name (`409`). It replaces steps 1 and 2 for a
tool that accepts an existing assembly; a tool that must only create a NEW one
checks `created` in the answer. Assets have the same route
(`POST /assets/get-or-create`).

1. Check the name is free in the library: no assembly
   (`GET /libraries/<library>/assemblies/<name>` → 404) and no asset of that
   name (asset and assembly names are shared within a library; the publish
   refuses the clash, `POST /assemblies` does not check it).
2. `POST /assemblies` `{"name", "library_id", "project_id", "description"}`:
   `publisher` in the project, `409` when the name is taken. The answer
   carries `id` and `uuid`: the tool stamps them in its file with `library`
   and `name` (ids are per database: sandbox ≠ production).
3. Publish with `assembly_id` from the stamp: the first publish adds the
   variant and its v001 to the reserved row; a library mismatch is refused.
   A publish by NAME does not stop at a reserved name: it publishes into it.
4. Undo / clean up: `DELETE /assemblies/<id>` deletes it only while it is
   empty (no variant, no motion; else `409`), with its project links and
   tags, in one transaction that takes the assembly's publish lock. Its
   creator or `supervisor`.

The reservation belongs to the project (any `publisher` of a linked project
may publish into it); `created_by` only says who reserved it.

## 3. Rules

### 3.1 The USD wins

The recipe must describe the layout: every instance has an item with the
member, variant and version of the file it references, and nothing else.
`maya_usd.utils.check_items_against_file` reports, per instance:

| level | when |
|---|---|
| error | an item with no instance, an instance with no item, another member / variant / version than the referenced file, an item without a version pin (it would publish the latest, not the file) |
| warning | the instance's `data` stamp disagrees with the file it references (a stale stamp: the file is what loads), or a file name that is not `<asset>_<variant>_vNNN` (nothing to check) |

`items_from_file` always pins the referenced file's version, never the stamp's.

### 3.2 What the API refuses

| rule | answer |
|---|---|
| `assembly_resources` paths start with the library's `root_path`, forward slashes (as every publish) | `400 assembly_resources[i]: ...` |
| a NEW assembly cannot take the name of an asset of its library, nor a new asset an assembly's (items name members by `asset_name` and an asset always wins that lookup). Existing entities are not checked | `400 library N already has an asset named ...` |
| `instance_name` unique in a version | `400 items[i]: instance_name 'x' is already used by items[j]` |
| every item resolves (member exists, its version exists, its looks exist in the pinned snapshot) | `400 items[i] <instance> (<member>/<variant>): ...` |
| every member is one the publisher may READ (another project's member, or one of a hidden library, is refused; admins place anything). Give access by linking the member to one of the publisher's projects, making it public, adding them to its project or a `viewer` library exception (`PERMISSIONS.md`) | `403` (AUTHZ_MODE) naming the members, rolled back |

`validate_assembly` lists all of them at once in `errors`, with `ok`, and
every `items[]` entry carries its `index` and `instance_name`.

## 4. Reading

| route | what |
|---|---|
| `GET /library/assets` | the catalog: assemblies are entries with `kind: "assembly"`, id `asm-<id>`, every variant and version, thumbnail / GLB of the newest version that has one |
| `GET /assembly-variant-versions/<id>/items[?lookset=]` | the recipe expanded (names, pinned versions, model / rig of the snapshot, `looks` per lookset; `?lookset` flattens one). Members the caller may not see come back **masked** (`masked: true`, names / ids / looks / instance name null) |
| `GET /assembly-variant-versions/<id>/looksets` | the lookset names of a version |
| `GET /assemblies/where-used` | the assemblies that use an asset member (`variant_id`, `variant_version_id`, `model_version_id`, `look_variant_version_id`, `rig_version_id`) or a nested set (`assembly_id`, `assembly_variant_id`, `assembly_variant_version_id`); `transitive` (default) climbs the nested chain, each row with `depth` and `via_assembly_variant_version_id`; only assemblies the caller may see |
| `GET /assemblies/<id>/motions`, `/assembly-motions/<id>/versions` | the motion tracks |
| `GET /library/assembly-variant-versions/<id>/previews` | the light per-lookset GLBs (section 5), signed, and `default_lookset`: the lookset the version's layout selects (recorded by the publish as `data.lookset` on the layout resource; the Asset Library opens the assembly at it) |
| `GET /resources/lookup?path=&match=exact\|suffix` | the resources at a path (leading slash optional; `suffix`: paths ending with it, `<set>/<variant>/<file>`), each with `published_in` (the variant / assembly versions). `export_stage` asks it before rewriting a layout (section 6) |

## 5. Media

| media | made by | registered |
|---|---|---|
| thumbnail PNG | `asset_library.media_gen` (Blender) or the publish | `type thumbnail` on the version |
| full GLB | the publish (`usd_to_glb.py`) | `type glb` |
| preview USDZ | `asset_library.usdz_preview` | `type usdz` |
| light GLB per lookset | `asset_library.assembly_preview`: the lookset resolved, textures ≤ 512 px, the DENSE meshes decimated to a triangle budget (default 150 000) | `type glb`, `data {"lookset", "preview": "light"}`, the file's selected lookset last |

`media_gen` / `usdz_preview` / `assembly_preview` take `--assembly-version-id N`
and register through `POST /assembly-variant-version-resources`
(`ResourceClient.link_to_assembly_variant_version`). The API container must
mount the storage so `/media/<id>` can read the files.

Measured on dojo (38 instances, 3.3 M triangles): the full GLB is 93 MB, the
light preview 4.2 MB (150 k triangles, ~26 s to make); the Asset Library's 3D
view loads it in 0.9 s against 4.7 s for the full one (local API).

## 6. Into a DCC

The Asset Library's **Reference** / **Import** send the entry's identity
(kind, name, library, variant, version number / id) and, for an assembly,
the lookset of the Details picker. `asset_library/srs_resolve`:

| DCC | Reference | Import |
|---|---|---|
| Maya (`import_maya`) | a root prim in the active mayaUsd stage (created when the scene has none) referencing the file, **stamped** with the identity in `data` (`maya_usd.import_usd`); the lookset selected | `mayaUSDImport`, the lookset as `primVariant` |
| Blender (`import_blender`) | import into a collection `<name>_<variant>_NNN`, identity in the custom property `srs_data`; the lookset through a wrapper layer (Blender's importer cannot pick variants) | the same, no collection |
| Unreal | `UsdStageActor` (dry run by default: not tested yet, `ASSET_LIBRARY_TEST_MODE=0` runs it) | `AssetImportTask` |
| standalone | copy into `ASSET_LIBRARY_DOWNLOADS` | idem |

The stamp closes the loop: a scene of stamped references exported with
`export_stage` gives items with the right identity (`items_from_file`), checked
against the layout and published as the next version.

A published layout is final: the `maya_usd` export UI passes
`export.published_layout_check()` to `export_stage`, which asks
`GET /resources/lookup?match=suffix` for `<set>/<variant>/<file>` and refuses
to rewrite a file that belongs to a published version (export the next
version instead). When the API cannot be reached it warns and exports.

## 7. Decisions and open points

Decided (2026-12-04), not to be built:

- **No artist publish tool** for assemblies: the `database_examples` scripts
  are the way to publish them.
- **Previews are made by hand**, for development tests: `media_gen`,
  `usdz_preview` and `assembly_preview` are not run by any publish, and there
  is no server-side preview generation.
- **A set only places what its publisher may read** (3.2): a member of
  another project is refused until it is shared with the publisher. Access
  removed later does not touch published sets: the member then shows masked
  to that user.

Open:

- The Unreal operations are untested against assemblies (assigned to Vi).
