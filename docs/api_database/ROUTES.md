# Routes reference

476 routes.

Every route of the API, generated from the code by
`docs/tools/gen_routes_md.py`: **do not edit by hand**, write the handler's
docstring and regenerate. Paths are shown without the `/asset-database` prefix
every route has. The description is the first sentence of the handler's
docstring, or (in *italics*) one guessed from the path when it has none.

Who may call what is decided by `app/authz.py` for every route (project
roles, library rules, admin-only routes): see the README "Authorization"
and `docs/ops/PERMISSIONS.md`. Request and response bodies are described in
the docstrings and in the design documents of each area.

## Service, identity and administration

| Method | Path | What | File |
|---|---|---|---|
| GET | `/` | Health check: `{"status": "ok", "service": ...}` (registered in `app/__init__.py`). | `__init__.py` |
| GET | `/health/volumes` | Volume / DB-target diagnostics: the DB actually connected vs `.env`, every `library.root_path` and a sample of resource files resolved inside the container (`?list=N`); 503 when unreachable. | `health.py` |
| GET | `/me` | The caller as the API sees it: email, user id, admin, `authz_mode`, projects + role, library exceptions, `library_access`, `curate_projects`, `shared_project`, `viewing_as_by`. | `me.py` |
| POST | `/admin/sync/shotgrid` | ShotGrid projects, users and project memberships, now. | `admin.py` |
| GET | `/admin/reset-test-data` | Which database would the reset hit? Read-only — touches nothing. | `admin.py` |
| POST | `/admin/reset-test-data` | Truncate all publish data. | `admin.py` |
| GET | `/users/<user_id>/access` | Admins only: a user's global roles, projects (role + sources) and the libraries those projects may publish into. | `user_access.py` |
| POST | `/users/<user_id>/projects` | Admins only: give a manual project role `{"project_id", "role"}`. | `user_access.py` |
| DELETE | `/users/<user_id>/projects/<project_id>` | Admins only: remove the manual project row (ShotGrid rows stay). | `user_access.py` |
| GET | `/projects/<project_id>/members` | ADMINS ONLY. Who is in a project: {"project": {"id", "name", "sg_id"}, "shared": bool, "members": [{"user_id", "email", "full_name", "role", "sources": [{"source", "role"}]}], "libraries": [<library name>, ...] \| null, "notes": [...]} role ... | `user_access.py` |
| POST | `/users/<user_id>/libraries` | Admins only: set a library exception `{"library_id", "role": "none" \| "viewer"}`. | `user_access.py` |
| DELETE | `/users/<user_id>/libraries/<library_id>` | Admins only: remove the library exception. | `user_access.py` |
| GET | `/libraries/<library_id>/access` | Admins only: visibility, publish projects, members and hidden-from of a library. | `library_access.py` |
| PUT | `/libraries/<library_id>/visibility` | Admins only: `{"visibility": "public" \| "private"}`. | `library_access.py` |
| POST | `/libraries/<library_id>/projects` | Admins only: let a project publish into the library `{"project_id"}`. | `library_access.py` |
| DELETE | `/libraries/<library_id>/projects/<project_id>` | Admins only: stop a project from publishing into the library (what is published stays). | `library_access.py` |
| GET | `/publish-log` | The publish log (`audit.publish_event`, migration 010), newest first, with filters and keyset paging; 503 before 010. See `docs/ops/PUBLISH_LOG_GUIDE.md`. | `publish_log.py` |
| GET | `/publish-log/<request_id>` | One publish log row by its `X-Request-Id`, with its files and (for admin, the publisher or a supervisor of its project) its `request_body`. | `publish_log.py` |

## People, projects, libraries, types

| Method | Path | What | File |
|---|---|---|---|
| GET | `/users` | *List* | `users.py` |
| POST | `/users` | *Create* | `users.py` |
| GET | `/users/<user_id>` | *One by id* | `users.py` |
| PUT | `/users/<user_id>` | *Update one by id* | `users.py` |
| DELETE | `/users/<user_id>` | *Delete one by id* | `users.py` |
| GET | `/users/email/<email>` | *By email* | `users.py` |
| GET | `/users/sg/<sg_id>` | *By ShotGrid id* | `users.py` |
| GET | `/projects` | *List* | `projects.py` |
| POST | `/projects` | *Create* | `projects.py` |
| GET | `/projects/<project_id>` | *One by id* | `projects.py` |
| PUT | `/projects/<project_id>` | *Update one by id* | `projects.py` |
| DELETE | `/projects/<project_id>` | *Delete one by id* | `projects.py` |
| GET | `/projects/name/<name>` | *By name* | `projects.py` |
| GET | `/projects/sg/<sg_id>` | *By ShotGrid id* | `projects.py` |
| GET | `/libraries` | Return all libraries ordered by name. | `libraries.py` |
| GET | `/libraries/<library_id>` | Return a single library by ID. | `libraries.py` |
| GET | `/libraries/by-name/<name>` | Return a single library by name. | `libraries.py` |
| GET | `/libraries/<library_id>/assets` | Return all assets that belong to a given library. | `libraries.py` |
| GET | `/libraries/<library_id>/published-versions` | Publication ledger: every version published to this library (the published_library_id snapshot on all 21 version branches), newest first. | `libraries.py` |
| POST | `/libraries` | Create a new library. | `libraries.py` |
| PATCH | `/libraries/<library_id>` | Update an existing library. | `libraries.py` |
| DELETE | `/libraries/<library_id>` | Delete a library. | `libraries.py` |
| GET | `/asset-types` | Return all asset type definitions. | `asset_types.py` |
| GET | `/asset-types/<type_id>` | Return a single asset type by ID. | `asset_types.py` |
| GET | `/asset-types/by-name/<name>` | Return a single asset type by name. | `asset_types.py` |
| POST | `/asset-types` | Create a new asset type. | `asset_types.py` |
| PATCH | `/asset-types/<type_id>` | Update an existing asset type. | `asset_types.py` |
| DELETE | `/asset-types/<type_id>` | Delete an asset type. | `asset_types.py` |

## Assets and project links

| Method | Path | What | File |
|---|---|---|---|
| GET | `/assets` | *List* | `assets.py` |
| POST | `/assets` | Create an asset. | `assets.py` |
| POST | `/assets/get-or-create` | The asset `name` of a library, created when it is missing: gives a tool the id / uuid BEFORE it exports and publishes (then publish with asset_id). | `assets.py` |
| GET | `/assets/<asset_id>` | *One by id* | `assets.py` |
| PUT | `/assets/<asset_id>` | *Update one by id* | `assets.py` |
| DELETE | `/assets/<asset_id>` | Simple delete — fails if the asset has related records. | `assets.py` |
| GET | `/assets/<asset_id>/validate-delete` | Dry-run validation for the cascade delete. | `assets.py` |
| DELETE | `/assets/<asset_id>/full` | Cascade delete — removes the asset and ALL related records: variants, representations, LODs, versions and resources. | `assets.py` |
| GET | `/assets/<asset_id>/projects` | Return the projects this asset is related to (M:N asset_project). | `assets.py` |
| GET | `/libraries/<library>/assets/<asset>` | Asset identity is (library, name): both segments accept a name or a numeric id. | `assets.py` |
| GET | `/assets/sg/<sg_id>` | *By ShotGrid id* | `assets.py` |
| POST | `/asset-projects` | Create an asset <-> project relation (M:N). | `asset_projects.py` |
| GET | `/asset-projects/asset/<asset_id>` | Return the asset_project association rows for an asset (viewer). | `asset_projects.py` |
| GET | `/asset-projects/project/<project_id>` | Return the asset_project association rows for a project (viewer there). | `asset_projects.py` |
| DELETE | `/asset-projects/<association_id>` | Remove an asset_project relation by its row id. | `asset_projects.py` |
| POST | `/project-links` | *Create* | `project_links.py` |
| GET | `/tags` | Every tag with how many assets / assemblies use it. | `tags.py` |
| PUT | `/tags/<name>` | *Update one by id* | `tags.py` |
| DELETE | `/tags/<name>` | *Delete one by id* | `tags.py` |
| GET | `/version-statuses` | The allowed version statuses (`type.version_status`, migration 007). | `tags.py` |
| GET | `/assets/<asset_id>/tags` | The tags of an asset. | `tags.py` |
| PUT | `/assets/<asset_id>/tags` | Replace the tags of an asset `{"tags": [...]}` (`supervisor`; `a-z 0-9 _`). | `tags.py` |
| GET | `/assemblies/<assembly_id>/tags` | The tags of an assembly. | `tags.py` |
| PUT | `/assemblies/<assembly_id>/tags` | Replace the tags of an assembly `{"tags": [...]}` (`supervisor`; `a-z 0-9 _`). | `tags.py` |

## Variants and the variant composition

| Method | Path | What | File |
|---|---|---|---|
| GET | `/variants` | *List* | `variants.py` |
| POST | `/variants` | *Create* | `variants.py` |
| GET | `/variants/<variant_id>` | *One by id* | `variants.py` |
| PUT | `/variants/<variant_id>` | *Update one by id* | `variants.py` |
| DELETE | `/variants/<variant_id>` | *Delete one by id* | `variants.py` |
| GET | `/assets/<asset_id>/variants` | *The variants of one asset* | `variants.py` |
| GET | `/assets/<asset_id>/variants/<name>` | *One variant of the asset, by name* | `variants.py` |
| GET | `/variant-versions` | *List* | `variant_versions.py` |
| POST | `/variant-versions` | *Create* | `variant_versions.py` |
| GET | `/variant-versions/<version_id>` | *One by id* | `variant_versions.py` |
| PUT | `/variant-versions/<version_id>` | status needs 'supervisor' and a value of type.version_status (007); version / name need admin (authz.FIELD_NEEDS). | `variant_versions.py` |
| DELETE | `/variant-versions/<version_id>` | *Delete one by id* | `variant_versions.py` |
| GET | `/variants/<variant_id>/versions` | *The versions of one variant* | `variant_versions.py` |
| GET | `/variants/<variant_id>/versions/latest` | *The latest version* | `variant_versions.py` |
| GET | `/variants/<variant_id>/versions/<version>` | *Version number N* | `variant_versions.py` |
| GET | `/variant-versions/<version_id>/composition` | The model_version + look_versions + light_versions this variant_version is composed of (carry-forward snapshot). | `variant_versions.py` |
| GET | `/summary/<library>/<asset>/<variant_name>` | Summary tree of one variant (`?variant_version=N` for that version's composition); library and asset by name or id; 404 when missing. | `variant_summary.py` |
| GET | `/libraries/<library>/assets/<asset>/representation-tree` | An asset's whole representation structure (variants -> model / look branches -> representations) in one answer; library and asset by name or id. | `representation_tree.py` |

## Models

| Method | Path | What | File |
|---|---|---|---|
| GET | `/models` | *List* | `models.py` |
| POST | `/models` | *Create* | `models.py` |
| GET | `/models/<model_id>` | *One by id* | `models.py` |
| DELETE | `/models/<model_id>` | *Delete one by id* | `models.py` |
| GET | `/variants/<variant_id>/model` | *The model of one variant* | `models.py` |
| GET | `/model-versions` | *List* | `model_versions.py` |
| POST | `/model-versions` | *Create* | `model_versions.py` |
| GET | `/model-versions/<version_id>` | *One by id* | `model_versions.py` |
| PUT | `/model-versions/<version_id>` | *Update one by id* | `model_versions.py` |
| DELETE | `/model-versions/<version_id>` | *Delete one by id* | `model_versions.py` |
| GET | `/models/<model_id>/versions` | *The versions of one model* | `model_versions.py` |
| GET | `/models/<model_id>/versions/latest` | *The latest version* | `model_versions.py` |
| GET | `/models/<model_id>/versions/<version>` | *Version number N* | `model_versions.py` |
| GET | `/model-versions/<version_id>/compatible-looks` | Every look_version under the same variant, annotated with its compatibility against this model_version: 'compatible' (a direct compatibility link exists) or 'unknown' (never declared). | `model_versions.py` |
| GET | `/model-versions/<version_id>/compatible-lights` | Every light_version under the same variant, annotated with its compatibility against this model_version: 'compatible' (a direct compatibility link exists) or 'unknown' (never declared). | `model_versions.py` |
| GET | `/model-versions/<version_id>/composition` | The representation_model_versions (hero vX, proxy vY, …) this model_version is composed of (carry-forward snapshot). | `model_versions.py` |
| GET | `/model-representations` | *List* | `model_representations.py` |
| POST | `/model-representations` | *Create* | `model_representations.py` |
| GET | `/model-representations/<rep_id>` | *One by id* | `model_representations.py` |
| PUT | `/model-representations/<rep_id>` | *Update one by id* | `model_representations.py` |
| DELETE | `/model-representations/<rep_id>` | *Delete one by id* | `model_representations.py` |
| GET | `/models/<model_id>/representations` | *The representations of one model* | `model_representations.py` |
| GET | `/models/<model_id>/representations/<name>` | *One representation of the model, by name* | `model_representations.py` |
| GET | `/representation-model-versions` | *List* | `representation_model_versions.py` |
| POST | `/representation-model-versions` | *Create* | `representation_model_versions.py` |
| GET | `/representation-model-versions/<version_id>` | *One by id* | `representation_model_versions.py` |
| PUT | `/representation-model-versions/<version_id>` | *Update one by id* | `representation_model_versions.py` |
| DELETE | `/representation-model-versions/<version_id>` | *Delete one by id* | `representation_model_versions.py` |
| GET | `/model-representations/<model_representation_id>/versions` | *The versions of one model representation* | `representation_model_versions.py` |
| GET | `/model-representations/<model_representation_id>/versions/latest` | *The latest version* | `representation_model_versions.py` |
| GET | `/model-representations/<model_representation_id>/versions/<version>` | *Version number N* | `representation_model_versions.py` |

## Looks

| Method | Path | What | File |
|---|---|---|---|
| GET | `/looks` | *List* | `looks.py` |
| POST | `/looks` | *Create* | `looks.py` |
| GET | `/looks/<look_id>` | *One by id* | `looks.py` |
| PUT | `/looks/<look_id>` | *Update one by id* | `looks.py` |
| DELETE | `/looks/<look_id>` | *Delete one by id* | `looks.py` |
| GET | `/variants/<variant_id>/looks` | *The looks of one variant* | `looks.py` |
| GET | `/variants/<variant_id>/looks/<name>` | *One look of the variant, by name* | `looks.py` |
| GET | `/look-versions` | *List* | `look_versions.py` |
| POST | `/look-versions` | *Create* | `look_versions.py` |
| GET | `/look-versions/<version_id>` | *One by id* | `look_versions.py` |
| PUT | `/look-versions/<version_id>` | *Update one by id* | `look_versions.py` |
| DELETE | `/look-versions/<version_id>` | *Delete one by id* | `look_versions.py` |
| GET | `/looks/<look_id>/versions` | *The versions of one look* | `look_versions.py` |
| GET | `/looks/<look_id>/versions/latest` | *The latest version* | `look_versions.py` |
| GET | `/looks/<look_id>/versions/<version>` | *Version number N* | `look_versions.py` |
| GET | `/look-versions/<version_id>/compatible-models` | Every model_version under the same variant, annotated with its compatibility against this look_version: 'compatible' (a direct compatibility link exists) or 'unknown' (never declared). | `look_versions.py` |
| GET | `/look-versions/<version_id>/compatible-textures` | Every texture_version under this look (any representation), annotated with its compatibility against this look_version: 'compatible' (a direct compatibility link exists) or 'unknown' (never declared). | `look_versions.py` |
| GET | `/look-versions/<version_id>/composition` | The look_variant_versions (default vX, red vY, …) this look_version is composed of (carry-forward snapshot). | `look_versions.py` |
| GET | `/look-variants` | *List* | `look_variants.py` |
| POST | `/look-variants` | *Create* | `look_variants.py` |
| GET | `/look-variants/<look_variant_id>` | *One by id* | `look_variants.py` |
| PUT | `/look-variants/<look_variant_id>` | *Update one by id* | `look_variants.py` |
| DELETE | `/look-variants/<look_variant_id>` | *Delete one by id* | `look_variants.py` |
| GET | `/looks/<look_id>/look-variants` | *The look variants of one look* | `look_variants.py` |
| GET | `/looks/<look_id>/look-variants/<name>` | *One look variant of the look, by name* | `look_variants.py` |
| GET | `/look-variant-versions` | *List* | `look_variant_versions.py` |
| POST | `/look-variant-versions` | *Create* | `look_variant_versions.py` |
| GET | `/look-variant-versions/<version_id>` | *One by id* | `look_variant_versions.py` |
| PUT | `/look-variant-versions/<version_id>` | *Update one by id* | `look_variant_versions.py` |
| DELETE | `/look-variant-versions/<version_id>` | *Delete one by id* | `look_variant_versions.py` |
| GET | `/look-variants/<look_variant_id>/versions` | *The versions of one look variant* | `look_variant_versions.py` |
| GET | `/look-variants/<look_variant_id>/versions/latest` | *The latest version* | `look_variant_versions.py` |
| GET | `/look-variants/<look_variant_id>/versions/<version>` | *Version number N* | `look_variant_versions.py` |
| GET | `/look-variant-versions/<version_id>/composition` | The look_representation_versions (hero vX, proxy vY, …) this look_variant_version is composed of (carry-forward snapshot). | `look_variant_versions.py` |
| GET | `/look-representations` | *List* | `look_representations.py` |
| POST | `/look-representations` | *Create* | `look_representations.py` |
| GET | `/look-representations/<rep_id>` | *One by id* | `look_representations.py` |
| PUT | `/look-representations/<rep_id>` | *Update one by id* | `look_representations.py` |
| DELETE | `/look-representations/<rep_id>` | *Delete one by id* | `look_representations.py` |
| GET | `/look-variants/<look_variant_id>/look-representations` | *The look representations of one look variant* | `look_representations.py` |
| GET | `/look-variants/<look_variant_id>/look-representations/<name>` | *One look representation of the look variant, by name* | `look_representations.py` |
| GET | `/look-representation-versions` | *List* | `look_representation_versions.py` |
| POST | `/look-representation-versions` | *Create* | `look_representation_versions.py` |
| GET | `/look-representation-versions/<version_id>` | *One by id* | `look_representation_versions.py` |
| PUT | `/look-representation-versions/<version_id>` | *Update one by id* | `look_representation_versions.py` |
| DELETE | `/look-representation-versions/<version_id>` | *Delete one by id* | `look_representation_versions.py` |
| GET | `/look-representations/<look_representation_id>/versions` | *The versions of one look representation* | `look_representation_versions.py` |
| GET | `/look-representations/<look_representation_id>/versions/latest` | *The latest version* | `look_representation_versions.py` |
| GET | `/look-representations/<look_representation_id>/versions/<version>` | *Version number N* | `look_representation_versions.py` |
| GET | `/look-representation-versions/<version_id>/composition` | What this look_representation_version (a look release) is composed of: the binding_version it pins, the texture_set_versions that binding assigns, and the texture_versions (maps) those texture sets use — one row per (texture set, map), so ... | `look_representation_versions.py` |

## Textures and texture sets

| Method | Path | What | File |
|---|---|---|---|
| GET | `/textures` | *List* | `textures.py` |
| POST | `/textures` | Create one texture map (name unique per look_representation). | `textures.py` |
| GET | `/textures/lookup` | Is this file already registered as a texture? ``?path=`` is matched exactly against resource.path (a second try swaps backslashes for slashes). | `textures.py` |
| POST | `/textures/lookup` | The same lookup for MANY files in one call (read-only; POST only to carry the list). | `textures.py` |
| GET | `/textures/<texture_id>` | *One by id* | `textures.py` |
| PUT | `/textures/<texture_id>` | Update the name / type of a texture map. | `textures.py` |
| DELETE | `/textures/<texture_id>` | *Delete one by id* | `textures.py` |
| GET | `/look-representations/<look_representation_id>/textures` | *The textures of one look representation* | `textures.py` |
| GET | `/look-representations/<look_representation_id>/textures/<name>` | One texture map by name. | `textures.py` |
| GET | `/texture-versions/<version_id>/compatible-looks` | Every look_version of the look this texture hangs under, annotated with its compatibility against this texture_version: 'compatible' (a direct compatibility link exists) or 'unknown' (never declared). | `texture_versions.py` |
| GET | `/texture-versions` | *List* | `texture_versions.py` |
| POST | `/texture-versions` | *Create* | `texture_versions.py` |
| GET | `/texture-versions/<version_id>` | *One by id* | `texture_versions.py` |
| PUT | `/texture-versions/<version_id>` | *Update one by id* | `texture_versions.py` |
| DELETE | `/texture-versions/<version_id>` | *Delete one by id* | `texture_versions.py` |
| GET | `/textures/<texture_id>/versions` | *The versions of one texture* | `texture_versions.py` |
| GET | `/textures/<texture_id>/versions/latest` | *The latest version* | `texture_versions.py` |
| GET | `/textures/<texture_id>/versions/<version>` | *Version number N* | `texture_versions.py` |
| GET | `/texture-sets` | *List* | `texture_sets.py` |
| GET | `/texture-sets/<texture_set_id>` | *One by id* | `texture_sets.py` |
| DELETE | `/texture-sets/<texture_set_id>` | *Delete one by id* | `texture_sets.py` |
| GET | `/texture-sets/<texture_set_id>/textures` | The texture set, one of its versions (the latest by default) with its material files, and every texture map that version uses, with the version it PINS and the LATEST version of the map: | `texture_sets.py` |
| GET | `/look-representations/<look_representation_id>/texture-sets` | *The texture sets of one look representation* | `texture_sets.py` |
| GET | `/look-representations/<look_representation_id>/texture-sets/<name>` | *One texture set of the look representation, by name* | `texture_sets.py` |
| GET | `/look-representations/<look_representation_id>/texture-sets/<name>/textures` | Same as /texture-sets/<id>/textures, addressing the set by name. | `texture_sets.py` |
| GET | `/texture-sets/<texture_set_id>/versions` | *The versions of one texture set* | `texture_sets.py` |
| GET | `/texture-sets/<texture_set_id>/versions/latest` | *The latest version* | `texture_sets.py` |
| GET | `/texture-sets/<texture_set_id>/versions/<version>` | *Version number N* | `texture_sets.py` |
| GET | `/texture-set-versions/<version_id>` | *One by id* | `texture_sets.py` |
| GET | `/texture-set-versions/<version_id>/composition` | The texture_versions this texture_set_version pins. | `texture_sets.py` |
| GET | `/look-representations/<look_representation_id>/binding-versions` | *The binding versions of one look representation* | `texture_sets.py` |
| GET | `/look-representations/<look_representation_id>/binding-versions/latest` | *The latest version* | `texture_sets.py` |
| GET | `/look-representations/<look_representation_id>/binding-versions/<version>` | *Version number N* | `texture_sets.py` |
| GET | `/binding-versions/<version_id>` | *One by id* | `texture_sets.py` |
| GET | `/binding-versions/<version_id>/composition` | The texture_set_versions this binding_version pins, and the texture_versions reached through them. | `texture_sets.py` |
| GET | `/libraries/<library>/assets/<asset>/texture-sets` | Every look_representation of an asset with its binding, its texture maps and its texture sets -- the quick way to ask "which texture sets does this asset have, at which version, which maps do they use, and where are the files?". | `texture_sets.py` |
| GET | `/libraries/<library>/assets/<asset>/shading` | Everything a tool needs before a publish_shading, in ONE call: what a look version of `?look_variant=` (default "default") under `?variant=` (default "default") has, and the version numbers that come next. | `texture_sets.py` |

## Lights

| Method | Path | What | File |
|---|---|---|---|
| GET | `/lights` | *List* | `lights.py` |
| POST | `/lights` | *Create* | `lights.py` |
| GET | `/lights/<light_id>` | *One by id* | `lights.py` |
| PUT | `/lights/<light_id>` | *Update one by id* | `lights.py` |
| DELETE | `/lights/<light_id>` | *Delete one by id* | `lights.py` |
| GET | `/variants/<variant_id>/lights` | *The lights of one variant* | `lights.py` |
| GET | `/variants/<variant_id>/lights/<name>` | *One light of the variant, by name* | `lights.py` |
| GET | `/light-versions` | *List* | `light_versions.py` |
| POST | `/light-versions` | *Create* | `light_versions.py` |
| GET | `/light-versions/<version_id>` | *One by id* | `light_versions.py` |
| PUT | `/light-versions/<version_id>` | *Update one by id* | `light_versions.py` |
| DELETE | `/light-versions/<version_id>` | *Delete one by id* | `light_versions.py` |
| GET | `/lights/<light_id>/versions` | *The versions of one light* | `light_versions.py` |
| GET | `/lights/<light_id>/versions/latest` | *The latest version* | `light_versions.py` |
| GET | `/lights/<light_id>/versions/<version>` | *Version number N* | `light_versions.py` |
| GET | `/light-versions/<version_id>/compatible-models` | Every model_version under the same variant, annotated with its compatibility against this light_version: 'compatible' (a direct compatibility link exists) or 'unknown' (never declared). | `light_versions.py` |
| GET | `/light-versions/<version_id>/composition` | The light_variant_versions (day vX, night vY, …) this light_version is composed of (carry-forward snapshot). | `light_versions.py` |
| GET | `/light-variants` | *List* | `light_variants.py` |
| POST | `/light-variants` | *Create* | `light_variants.py` |
| GET | `/light-variants/<light_variant_id>` | *One by id* | `light_variants.py` |
| PUT | `/light-variants/<light_variant_id>` | *Update one by id* | `light_variants.py` |
| DELETE | `/light-variants/<light_variant_id>` | *Delete one by id* | `light_variants.py` |
| GET | `/lights/<light_id>/light-variants` | *The light variants of one light* | `light_variants.py` |
| GET | `/lights/<light_id>/light-variants/<name>` | *One light variant of the light, by name* | `light_variants.py` |
| GET | `/light-variant-versions` | *List* | `light_variant_versions.py` |
| POST | `/light-variant-versions` | *Create* | `light_variant_versions.py` |
| GET | `/light-variant-versions/<version_id>` | *One by id* | `light_variant_versions.py` |
| PUT | `/light-variant-versions/<version_id>` | *Update one by id* | `light_variant_versions.py` |
| DELETE | `/light-variant-versions/<version_id>` | *Delete one by id* | `light_variant_versions.py` |
| GET | `/light-variants/<light_variant_id>/versions` | *The versions of one light variant* | `light_variant_versions.py` |
| GET | `/light-variants/<light_variant_id>/versions/latest` | *The latest version* | `light_variant_versions.py` |
| GET | `/light-variants/<light_variant_id>/versions/<version>` | *Version number N* | `light_variant_versions.py` |

## Motions

| Method | Path | What | File |
|---|---|---|---|
| GET | `/motions` | *List* | `motions.py` |
| POST | `/motions` | *Create* | `motions.py` |
| GET | `/motions/<motion_id>` | *One by id* | `motions.py` |
| PUT | `/motions/<motion_id>` | *Update one by id* | `motions.py` |
| DELETE | `/motions/<motion_id>` | *Delete one by id* | `motions.py` |
| GET | `/assets/<asset_id>/motions` | *The motions of one asset* | `motions.py` |
| GET | `/assets/<asset_id>/motions/<name>` | *One motion of the asset, by name* | `motions.py` |
| GET | `/libraries/<library>/assets/<asset>/motions` | Motions of an asset addressed by its (library, name) identity. | `motions.py` |
| GET | `/motion-versions` | *List* | `motion_versions.py` |
| POST | `/motion-versions` | *Create* | `motion_versions.py` |
| GET | `/motion-versions/<version_id>` | *One by id* | `motion_versions.py` |
| PUT | `/motion-versions/<version_id>` | *Update one by id* | `motion_versions.py` |
| DELETE | `/motion-versions/<version_id>` | *Delete one by id* | `motion_versions.py` |
| GET | `/motions/<motion_id>/versions` | *The versions of one motion* | `motion_versions.py` |
| GET | `/motions/<motion_id>/versions/latest` | *The latest version* | `motion_versions.py` |
| GET | `/motions/<motion_id>/versions/<version>` | *Version number N* | `motion_versions.py` |

## Assemblies

| Method | Path | What | File |
|---|---|---|---|
| GET | `/assemblies` | *List* | `assemblies.py` |
| POST | `/assemblies` | Create an assembly; 'project_id' (or the removed 'belongs_project_id' of older clients, migration 008) becomes its first project link; omitted, the default project, as the publishes (AUTHZ_SHARED_PROJECT, else the public project: sg_id -1, ... | `assemblies.py` |
| POST | `/assemblies/get-or-create` | The assembly `name` of a library, created EMPTY (no variant, no version) when it is missing: POST /assets/get-or-create for assemblies, same body (without sg_id / asset_type_id), answers ({"assembly": row, "created"}) and permissions. | `assemblies.py` |
| GET | `/libraries/<library>/assemblies/<assembly>` | Assembly identity is (library, name): both segments accept a name or a numeric id. | `assemblies.py` |
| GET | `/assemblies/<assembly_id>` | *One by id* | `assemblies.py` |
| PUT | `/assemblies/<assembly_id>` | *Update one by id* | `assemblies.py` |
| DELETE | `/assemblies/<assembly_id>` | Delete an EMPTY assembly (no variant, no motion): undoes a name reserved with POST /asset-database/assemblies that was never published. | `assemblies.py` |
| GET | `/assemblies/<assembly_id>/projects` | *The projects of one assembly* | `assemblies.py` |
| POST | `/assemblies/<assembly_id>/projects` | Link the assembly to one more project: supervisor in the assembly and in the project, and the project -> library pair (authz.require_link). | `assemblies.py` |
| DELETE | `/assemblies/<assembly_id>/projects/<project_id>` | Unlink the assembly from a project: supervisor in the assembly and in the project (authz.require_link). | `assemblies.py` |
| GET | `/assemblies/<assembly_id>/variants` | *The variants of one assembly* | `assemblies.py` |
| POST | `/assemblies/<assembly_id>/variants` | *Add / create under the parent* | `assemblies.py` |
| GET | `/assemblies/<assembly_id>/variants/<name>` | *One variant of the assembly, by name* | `assemblies.py` |
| GET | `/assembly-variants/<assembly_variant_id>` | *One by id* | `assemblies.py` |
| GET | `/assembly-variants/<assembly_variant_id>/versions` | *The versions of one assembly variant* | `assemblies.py` |
| GET | `/assembly-variants/<assembly_variant_id>/versions/latest` | *The latest version* | `assemblies.py` |
| GET | `/assembly-variant-versions/<version_id>` | *One by id* | `assemblies.py` |
| PUT | `/assembly-variant-versions/<version_id>` | Body {"status", "modified_by"}: status needs 'supervisor' in a project of the assembly and a value of type.version_status (007); any other field is refused by authz (admin) and ignored here. | `assemblies.py` |
| GET | `/assembly-variant-versions/<version_id>/items` | The recipe of one assembly_variant_version, expanded with asset (+ its library) / variant names, the pinned variant_version number, the derived model/rig version numbers and `looks` (every lookset's selection per instance). | `assemblies.py` |
| GET | `/assembly-variant-versions/<version_id>/looksets` | The lookset NAMES this assembly variant version carries (the USD `lookset` variantSet: default / red / mix ...). | `assemblies.py` |
| GET | `/assembly-variant-versions/<version_id>/resources` | *The resources of one assembly variant version* | `assemblies.py` |
| GET | `/assemblies/where-used` | Which assembly variant versions use a member — impact query before/after a republish. | `assemblies.py` |
| GET | `/assembly-motions` | *List* | `assembly_motions.py` |
| POST | `/assembly-motions` | *Create* | `assembly_motions.py` |
| GET | `/assembly-motions/<motion_id>` | *One by id* | `assembly_motions.py` |
| PUT | `/assembly-motions/<motion_id>` | *Update one by id* | `assembly_motions.py` |
| DELETE | `/assembly-motions/<motion_id>` | *Delete one by id* | `assembly_motions.py` |
| GET | `/assemblies/<assembly_id>/motions` | *The motions of one assembly* | `assembly_motions.py` |
| GET | `/assemblies/<assembly_id>/motions/<name>` | *One motion of the assembly, by name* | `assembly_motions.py` |
| GET | `/libraries/<library>/assemblies/<assembly>/motions` | Motions of an assembly addressed by its (library, name) identity. | `assembly_motions.py` |
| GET | `/assembly-motions/<motion_id>/versions` | *The versions of one assembly motion* | `assembly_motions.py` |
| GET | `/assembly-motions/<motion_id>/versions/latest` | *The latest version* | `assembly_motions.py` |
| GET | `/assembly-motions/<motion_id>/versions/<version>` | *Version number N* | `assembly_motions.py` |
| GET | `/assembly-motion-versions/<version_id>` | *One by id* | `assembly_motions.py` |
| PUT | `/assembly-motion-versions/<version_id>` | *Update one by id* | `assembly_motions.py` |
| DELETE | `/assembly-motion-versions/<version_id>` | *Delete one by id* | `assembly_motions.py` |

## Episodes, sequences, shots

| Method | Path | What | File |
|---|---|---|---|
| GET | `/episodes` | *List* | `episodes.py` |
| POST | `/episodes` | Needs 'publisher' in project_id (authz.check_create); created_by is the token's user. | `episodes.py` |
| GET | `/episodes/<episode_id>` | *One by id* | `episodes.py` |
| PUT | `/episodes/<episode_id>` | *Update one by id* | `episodes.py` |
| DELETE | `/episodes/<episode_id>` | Deleting an episode with sequences fails by FK RESTRICT (deliberate protection — move or delete the sequences first). | `episodes.py` |
| GET | `/projects/<project>/episodes` | *The episodes of one project* | `episodes.py` |
| GET | `/projects/<project>/episodes/<episode>` | Episode identity is (project, name): both segments accept a name or a numeric id. | `episodes.py` |
| GET | `/episodes/<episode_id>/sequences` | *The sequences of one episode* | `episodes.py` |
| GET | `/episodes/<episode_id>/sequences/<name>` | *One sequence of the episode, by name* | `episodes.py` |
| GET | `/sequences` | *List* | `sequences.py` |
| POST | `/sequences` | Needs 'publisher' in project_id, and with a library_id the project -> library pair + no 'none' exception on it (authz.check_create); created_by is the token's user. | `sequences.py` |
| GET | `/sequences/<sequence_id>` | *One by id* | `sequences.py` |
| PUT | `/sequences/<sequence_id>` | *Update one by id* | `sequences.py` |
| DELETE | `/sequences/<sequence_id>` | Deleting a sequence with shots fails by FK RESTRICT (deliberate protection — move or delete the shots first). | `sequences.py` |
| GET | `/sequences/<sequence_id>/validate-delete` | Dry-run validation for the cascade delete: a summary of every record that WOULD be deleted. | `sequences.py` |
| DELETE | `/sequences/<sequence_id>/full` | Cascade delete — removes the sequence and ALL related records: variants, versions, items, camera/light/layout/previs tracks, links and resources. | `sequences.py` |
| GET | `/projects/<project>/sequences` | Every sequence of the project, with or without an episode. | `sequences.py` |
| GET | `/projects/<project>/sequences/<sequence>` | A NAME only matches EPISODE-LESS sequences (with an episode the name is only unique within it — use /episodes/<id>/sequences/<name>). | `sequences.py` |
| GET | `/sequences/<sequence_id>/shots` | *The shots of one sequence* | `sequences.py` |
| GET | `/sequences/<sequence_id>/shots/<name>` | *One shot of the sequence, by name* | `sequences.py` |
| GET | `/sequences/<sequence_id>/variants` | *The variants of one sequence* | `sequences.py` |
| POST | `/sequences/<sequence_id>/variants` | *Add / create under the parent* | `sequences.py` |
| GET | `/sequences/<sequence_id>/variants/<name>` | *One variant of the sequence, by name* | `sequences.py` |
| GET | `/sequence-variants/<sequence_variant_id>` | *One by id* | `sequences.py` |
| GET | `/sequence-variants/<sequence_variant_id>/versions` | *The versions of one sequence variant* | `sequences.py` |
| GET | `/sequence-variants/<sequence_variant_id>/versions/latest` | *The latest version* | `sequences.py` |
| GET | `/sequence-variants/<sequence_variant_id>/versions/<number>` | *Version number N* | `sequences.py` |
| GET | `/sequence-variant-versions/<version_id>` | *One by id* | `sequences.py` |
| GET | `/sequence-variant-versions/<version_id>/items` | The recipe of one sequence_variant_version, expanded with asset/assembly (+ library) / variant names, the pinned version numbers, the derived model/rig version numbers and `looks` (every lookset's selection per instance). | `sequences.py` |
| GET | `/sequence-variant-versions/<version_id>/looksets` | The lookset NAMES this sequence variant version carries. | `sequences.py` |
| GET | `/sequence-variant-versions/<version_id>/resources` | *The resources of one sequence variant version* | `sequences.py` |
| GET | `/sequence-variant-versions/<version_id>/tracks` | The COMPOSITION of this sequence version: which track versions (previs / layouts / cameras / lights) it declared it was assembled from at publish time (the `tracks` spec of /publish/sequence). | `sequences.py` |
| GET | `/sequences/where-used` | Which sequence variant versions reference a given asset variant / variant_version (the pin) / assembly_variant_version (assembly member pin) — impact query before/after a republish. | `sequences.py` |
| GET | `/sequence-variants/<sequence_variant_id>/cameras` | *The cameras of one sequence variant* | `sequences.py` |
| GET | `/sequence-variants/<sequence_variant_id>/cameras/<name>` | *One camera of the sequence variant, by name* | `sequences.py` |
| GET | `/sequence-cameras/<camera_id>` | *One by id* | `sequences.py` |
| PUT | `/sequence-cameras/<camera_id>` | Editorial update of the camera's CURRENT frame range (cut_in/cut_out — versions snapshot it at publish time; an explicit cut on /publish/sequence-camera refreshes it too). | `sequences.py` |
| GET | `/sequence-cameras/<camera_id>/versions` | *The versions of one sequence camera* | `sequences.py` |
| GET | `/sequence-cameras/<camera_id>/versions/latest` | *The latest version* | `sequences.py` |
| GET | `/sequence-cameras/<camera_id>/versions/<number>` | *Version number N* | `sequences.py` |
| GET | `/sequence-camera-versions/<version_id>` | *One by id* | `sequences.py` |
| GET | `/sequence-camera-versions/<version_id>/resources` | *The resources of one sequence camera version* | `sequences.py` |
| GET | `/sequence-variants/<sequence_variant_id>/lights` | *The lights of one sequence variant* | `sequences.py` |
| GET | `/sequence-variants/<sequence_variant_id>/lights/<name>` | *One light of the sequence variant, by name* | `sequences.py` |
| GET | `/sequence-lights/<light_id>` | *One by id* | `sequences.py` |
| GET | `/sequence-lights/<light_id>/versions` | *The versions of one sequence light* | `sequences.py` |
| GET | `/sequence-lights/<light_id>/versions/latest` | *The latest version* | `sequences.py` |
| GET | `/sequence-lights/<light_id>/versions/<number>` | *Version number N* | `sequences.py` |
| GET | `/sequence-light-versions/<version_id>` | *One by id* | `sequences.py` |
| GET | `/sequence-light-versions/<version_id>/resources` | *The resources of one sequence light version* | `sequences.py` |
| GET | `/sequence-variants/<sequence_variant_id>/layouts` | *The layouts of one sequence variant* | `sequences.py` |
| GET | `/sequence-variants/<sequence_variant_id>/layouts/<name>` | *One layout of the sequence variant, by name* | `sequences.py` |
| GET | `/sequence-layouts/<layout_id>` | *One by id* | `sequences.py` |
| GET | `/sequence-layouts/<layout_id>/versions` | *The versions of one sequence layout* | `sequences.py` |
| GET | `/sequence-layouts/<layout_id>/versions/latest` | *The latest version* | `sequences.py` |
| GET | `/sequence-layouts/<layout_id>/versions/<number>` | *Version number N* | `sequences.py` |
| GET | `/sequence-layout-versions/<version_id>` | *One by id* | `sequences.py` |
| GET | `/sequence-layout-versions/<version_id>/resources` | *The resources of one sequence layout version* | `sequences.py` |
| GET | `/sequence-variants/<sequence_variant_id>/previs` | *The previs of one sequence variant* | `sequences.py` |
| GET | `/sequence-variants/<sequence_variant_id>/previs/<name>` | *One previs of the sequence variant, by name* | `sequences.py` |
| GET | `/sequence-previs/<previs_id>` | *One by id* | `sequences.py` |
| GET | `/sequence-previs/<previs_id>/versions` | *The versions of one sequence previs* | `sequences.py` |
| GET | `/sequence-previs/<previs_id>/versions/latest` | *The latest version* | `sequences.py` |
| GET | `/sequence-previs/<previs_id>/versions/<number>` | *Version number N* | `sequences.py` |
| GET | `/sequence-previs-versions/<version_id>` | *One by id* | `sequences.py` |
| GET | `/sequence-previs-versions/<version_id>/resources` | *The resources of one sequence previs version* | `sequences.py` |
| GET | `/shots` | *List* | `shots.py` |
| POST | `/shots` | Needs 'publisher' in project_id + the project -> library pair + no 'none' exception on library_id (authz.check_create); created_by is the token's user. | `shots.py` |
| GET | `/shots/<shot_id>` | *One by id* | `shots.py` |
| PUT | `/shots/<shot_id>` | Editorial updates: name, description, sg_id, the CURRENT cut (cut_in/cut_out — versions snapshot it at publish time), data. | `shots.py` |
| DELETE | `/shots/<shot_id>` | *Delete one by id* | `shots.py` |
| GET | `/shots/<shot_id>/validate-delete` | Dry-run validation for the cascade delete: a summary of every record that WOULD be deleted. | `shots.py` |
| DELETE | `/shots/<shot_id>/full` | Cascade delete — removes the shot and ALL related records: variants, versions, items, camera/light tracks and resources. | `shots.py` |
| GET | `/projects/<project>/shots` | Every shot of the project, with or without a sequence. | `shots.py` |
| GET | `/projects/<project>/shots/<shot>` | A NAME only matches SEQUENCE-LESS shots (with a sequence the name is only unique within it — use /sequences/<id>/shots/<name>). | `shots.py` |
| GET | `/shots/<shot_id>/variants` | *The variants of one shot* | `shots.py` |
| POST | `/shots/<shot_id>/variants` | *Add / create under the parent* | `shots.py` |
| GET | `/shots/<shot_id>/variants/<name>` | *One variant of the shot, by name* | `shots.py` |
| GET | `/shot-variants/<shot_variant_id>` | *One by id* | `shots.py` |
| GET | `/shot-variants/<shot_variant_id>/versions` | *The versions of one shot variant* | `shots.py` |
| GET | `/shot-variants/<shot_variant_id>/versions/latest` | *The latest version* | `shots.py` |
| GET | `/shot-variants/<shot_variant_id>/versions/<number>` | *Version number N* | `shots.py` |
| GET | `/shot-variant-versions/<version_id>` | *One by id* | `shots.py` |
| GET | `/shot-variant-versions/<version_id>/items` | The recipe of one shot_variant_version, expanded with asset/assembly (+ library) / variant names, the pinned version numbers, the derived model/rig version numbers and `looks` (every lookset's selection per instance). | `shots.py` |
| GET | `/shot-variant-versions/<version_id>/looksets` | The lookset NAMES this shot variant version carries. | `shots.py` |
| GET | `/shot-variant-versions/<version_id>/resources` | *The resources of one shot variant version* | `shots.py` |
| GET | `/shot-variant-versions/<version_id>/tracks` | The COMPOSITION of this shot version: which track versions (previs / layouts / cameras / lights) it declared it was assembled from at publish time (the `tracks` spec of /publish/shot). | `shots.py` |
| GET | `/shots/where-used` | Which shot variant versions reference a given asset variant / variant_version (the pin) / assembly_variant_version (assembly member pin) — impact query before/after a republish. | `shots.py` |
| GET | `/shot-variants/<shot_variant_id>/cameras` | *The cameras of one shot variant* | `shots.py` |
| GET | `/shot-variants/<shot_variant_id>/cameras/<name>` | *One camera of the shot variant, by name* | `shots.py` |
| GET | `/shot-cameras/<camera_id>` | *One by id* | `shots.py` |
| GET | `/shot-cameras/<camera_id>/versions` | *The versions of one shot camera* | `shots.py` |
| GET | `/shot-cameras/<camera_id>/versions/latest` | *The latest version* | `shots.py` |
| GET | `/shot-cameras/<camera_id>/versions/<number>` | *Version number N* | `shots.py` |
| GET | `/shot-camera-versions/<version_id>` | *One by id* | `shots.py` |
| GET | `/shot-camera-versions/<version_id>/resources` | *The resources of one shot camera version* | `shots.py` |
| GET | `/shot-variants/<shot_variant_id>/lights` | *The lights of one shot variant* | `shots.py` |
| GET | `/shot-variants/<shot_variant_id>/lights/<name>` | *One light of the shot variant, by name* | `shots.py` |
| GET | `/shot-lights/<light_id>` | *One by id* | `shots.py` |
| GET | `/shot-lights/<light_id>/versions` | *The versions of one shot light* | `shots.py` |
| GET | `/shot-lights/<light_id>/versions/latest` | *The latest version* | `shots.py` |
| GET | `/shot-lights/<light_id>/versions/<number>` | *Version number N* | `shots.py` |
| GET | `/shot-light-versions/<version_id>` | *One by id* | `shots.py` |
| GET | `/shot-light-versions/<version_id>/resources` | *The resources of one shot light version* | `shots.py` |
| GET | `/shot-variants/<shot_variant_id>/layouts` | *The layouts of one shot variant* | `shots.py` |
| GET | `/shot-variants/<shot_variant_id>/layouts/<name>` | *One layout of the shot variant, by name* | `shots.py` |
| GET | `/shot-layouts/<layout_id>` | *One by id* | `shots.py` |
| GET | `/shot-layouts/<layout_id>/versions` | *The versions of one shot layout* | `shots.py` |
| GET | `/shot-layouts/<layout_id>/versions/latest` | *The latest version* | `shots.py` |
| GET | `/shot-layouts/<layout_id>/versions/<number>` | *Version number N* | `shots.py` |
| GET | `/shot-layout-versions/<version_id>` | *One by id* | `shots.py` |
| GET | `/shot-layout-versions/<version_id>/resources` | *The resources of one shot layout version* | `shots.py` |
| GET | `/shot-variants/<shot_variant_id>/previs` | *The previs of one shot variant* | `shots.py` |
| GET | `/shot-variants/<shot_variant_id>/previs/<name>` | *One previs of the shot variant, by name* | `shots.py` |
| GET | `/shot-previs/<previs_id>` | *One by id* | `shots.py` |
| GET | `/shot-previs/<previs_id>/versions` | *The versions of one shot previs* | `shots.py` |
| GET | `/shot-previs/<previs_id>/versions/latest` | *The latest version* | `shots.py` |
| GET | `/shot-previs/<previs_id>/versions/<number>` | *Version number N* | `shots.py` |
| GET | `/shot-previs-versions/<version_id>` | *One by id* | `shots.py` |
| GET | `/shot-previs-versions/<version_id>/resources` | *The resources of one shot previs version* | `shots.py` |

## Resources, files and media

| Method | Path | What | File |
|---|---|---|---|
| GET | `/resources` | *List* | `resources.py` |
| POST | `/resources` | *Create* | `resources.py` |
| GET | `/resources/<resource_id>` | *One by id* | `resources.py` |
| PUT | `/resources/<resource_id>` | *Update one by id* | `resources.py` |
| DELETE | `/resources/<resource_id>` | *Delete one by id* | `resources.py` |
| GET | `/resources/type/<type>` | *By resource type* | `resources.py` |
| GET | `/resources/lookup` | Resources recorded at a path, each with `published_in`: the variant / assembly versions it is published with ([] = registered but in no version). | `resources.py` |
| GET | `/variant-versions/<version_id>/files` | Every file a variant version needs on disk (its USDs plus every composed version's files, every UDIM tile): `{kind, version_id, count, hidden_members, files: [...]}` (PIPELINE-2324). | `version_files.py` |
| GET | `/assembly-variant-versions/<version_id>/files` | Every file an assembly version needs, down every nested member; members the caller may not read are left out and counted in `hidden_members`. | `version_files.py` |
| GET | `/library/assets` | Flat catalog listing for the library grid. | `library_catalog.py` |
| GET | `/library/variant-versions/<variant_version_id>/previews` | GLB / thumbnail previews of one variant_version per representation (hero / proxy / card) and per look variant x representation, for the drawer's 3D view selector. | `library_catalog.py` |
| GET | `/library/assembly-variant-versions/<version_id>/previews` | The light 3D previews of one assembly_variant_version, one per lookset (asset_library assembly_preview.py), for the drawer's lookset picker: {"assembly_variant_version_id", "default_lookset", "looksets": [{lookset, resource_id, ... | `library_catalog.py` |
| GET | `/media/<resource_id>` | *One by id* | `media.py` |
| GET | `/media/<resource_id>/files/<token>/<name>` | A texture of the .mtlx resource `resource_id` (the URLs _serve_mtlx writes). | `media.py` |

## Publishing

| Method | Path | What | File |
|---|---|---|---|
| POST | `/publish/model` | Publish the MODEL branch in one call: asset → variant → model → model_representation (e.g. hero/proxy) → lod, creating a new version at each level and linking any provided resources. | `publish.py` |
| POST | `/publish/look` | Publish the LOOK branch in one call: asset → variant → look → look_variant → look_representation → texture, creating a new version at each level and linking any provided resources. | `publish.py` |
| POST | `/publish/models` | Publish SEVERAL model representations (e.g. proxy + hero) in ONE call. | `publish.py` |
| POST | `/publish/models/validate` | Dry run of publish_models — writes nothing. | `publish.py` |
| POST | `/publish/model/validate` | Dry run of publish_model: resolves which nodes already exist and reports the next version number at each level. | `publish.py` |
| POST | `/publish/look/validate` | Dry run of publish_look: resolves which nodes already exist and reports the next version number at each level. | `publish.py` |
| POST | `/publish/looks` | Publish SEVERAL look representations (e.g. hero + proxy + card) in ONE call. | `publish.py` |
| POST | `/publish/looks/validate` | Dry run of publish_looks — writes nothing. | `publish.py` |
| POST | `/publish/shading` | ONE publish session of a look. | `publish.py` |
| POST | `/publish/shading/validate` | Dry run of publish_shading — runs the real publish in a transaction that is always rolled back: same errors, same response shape (plus dry_run=true), nothing written. | `publish.py` |
| POST | `/publish/rig` | Publish the RIG branch in one call: asset → variant → rig → rig_version (0..1 rig per variant; rig files are resources of rig_version — no representations level). | `publish.py` |
| POST | `/publish/rig/validate` | Dry run of publish_rig — writes nothing. | `publish.py` |
| POST | `/publish/light` | Publish the LIGHT branch in one call: asset → variant → light → light_variant (mirror of the top two look levels — no representations). | `publish.py` |
| POST | `/publish/light/validate` | Dry run of publish_light — writes nothing. | `publish.py` |
| POST | `/publish/assembly` | THE assembly publish: resolve-or-create assembly (library_id required when new) → variant (created if missing), then create a NEW assembly_variant_version with the COMPLETE recipe (items required — no carry-forward; removing an asset = ... | `publish.py` |
| POST | `/publish/assembly/validate` | Dry run of publish_assembly — resolves the assembly, its next version and every item spec (per-item errors reported inline). | `publish.py` |
| POST | `/publish/motion` | Publish the MOTION track in one call: asset → motion → motion_version. | `publish.py` |
| POST | `/publish/motion/validate` | Dry run of publish_motion — writes nothing. | `publish.py` |
| POST | `/publish/assembly-motion` | Publish the assembly MOTION track in one call: assembly → motion → assembly_motion_version. | `publish.py` |
| POST | `/publish/assembly-motion/validate` | Dry run of publish_assembly_motion — writes nothing. | `publish.py` |
| POST | `/publish/shot` | THE shot publish: resolve-or-create the editorial chain — project (must exist) → episode? → sequence? → shot (library_id required when new) → variant — then create a NEW shot_variant_version with the COMPLETE recipe (items required — no ... | `publish.py` |
| POST | `/publish/shot/validate` | Dry run of publish_shot — resolves the editorial chain, the next version and every item spec (per-item errors reported inline). | `publish.py` |
| POST | `/publish/shot-camera` | Publish the CAMERA track of a shot variant: shot → variant → camera → shot_camera_version. | `publish.py` |
| POST | `/publish/shot-camera/validate` | Dry run of publish_shot_camera — writes nothing. | `publish.py` |
| POST | `/publish/shot-light` | Publish the LIGHT track of a shot variant: shot → variant → light → shot_light_version. | `publish.py` |
| POST | `/publish/shot-light/validate` | Dry run of publish_shot_light — writes nothing. | `publish.py` |
| POST | `/publish/shot-layout` | Publish the LAYOUT track of a shot variant: shot → variant → layout → shot_layout_version. | `publish.py` |
| POST | `/publish/shot-layout/validate` | Dry run of publish_shot_layout — writes nothing. | `publish.py` |
| POST | `/publish/shot-previs` | Publish the PREVIS track of a shot variant: shot → variant → previs → shot_previs_version. | `publish.py` |
| POST | `/publish/shot-previs/validate` | Dry run of publish_shot_previs — writes nothing. | `publish.py` |
| POST | `/publish/sequence` | THE sequence publish: resolve-or-create the editorial chain — project (must exist) → episode? → sequence (library_id required when new or when the sequence has no library yet) → variant — then create a NEW sequence_variant_version with the ... | `publish.py` |
| POST | `/publish/sequence/validate` | Dry run of publish_sequence — resolves the editorial chain, the next version and every item/track spec (per-entry errors reported inline). | `publish.py` |
| POST | `/publish/sequence-camera` | Publish the CAMERA track of a sequence variant: sequence → variant → camera → sequence_camera_version. | `publish.py` |
| POST | `/publish/sequence-camera/validate` | Dry run of publish_sequence_camera — writes nothing. | `publish.py` |
| POST | `/publish/sequence-light` | Publish the LIGHT track of a sequence variant: sequence → variant → light → sequence_light_version — the sequence's MASTER lighting. | `publish.py` |
| POST | `/publish/sequence-light/validate` | Dry run of publish_sequence_light — writes nothing. | `publish.py` |
| POST | `/publish/sequence-layout` | Publish the LAYOUT track of a sequence variant: sequence → variant → layout → sequence_layout_version. | `publish.py` |
| POST | `/publish/sequence-layout/validate` | Dry run of publish_sequence_layout — writes nothing. | `publish.py` |
| POST | `/publish/sequence-previs` | Publish the PREVIS track of a sequence variant: sequence → variant → previs → sequence_previs_version. | `publish.py` |
| POST | `/publish/sequence-previs/validate` | Dry run of publish_sequence_previs — writes nothing. | `publish.py` |

## Compatibility

| Method | Path | What | File |
|---|---|---|---|
| POST | `/compatibility/model-look` | Declare model_version <-> look_version pairs 'compatible' (default) or 'incompatible' via `status`. | `compatibility.py` |
| DELETE | `/compatibility/model-look/<model_version_id>/<look_version_id>` | Remove one model_version <-> look_version pair (back to 'unknown'). | `compatibility.py` |
| POST | `/compatibility/look-texture` | Declare look_version <-> texture_version pairs 'compatible' (default) or 'incompatible' via `status`. | `compatibility.py` |
| DELETE | `/compatibility/look-texture/<look_version_id>/<texture_version_id>` | Remove one look_version <-> texture_version pair (back to 'unknown'). | `compatibility.py` |
| POST | `/compatibility/model-light` | Declare model_version <-> light_version pairs 'compatible' (default) or 'incompatible' via `status`. | `compatibility.py` |
| DELETE | `/compatibility/model-light/<model_version_id>/<light_version_id>` | Remove one model_version <-> light_version pair (back to 'unknown'). | `compatibility.py` |

## ShotGrid links

| Method | Path | What | File |
|---|---|---|---|
| PATCH | `/resources/sg` | Many files in one call, all or nothing (a publish can register hundreds of tiles). | `shotgrid_links.py` |
| GET | `/resources/sg/<sg_published_file_id>` | Every file of one SG PublishedFile (several for a UDIM map); [] if none. | `shotgrid_links.py` |

## Other

| Method | Path | What | File |
|---|---|---|---|
| GET | `/me/favorites` | The caller's favorites: {"assets": [id, ...], "assemblies": [id, ...]}, newest first. | `favorites.py` |
| PUT | `/me/favorites/<kind>/<entity_id>` | Mark an asset (<kind> = assets) or assembly (assemblies) as the caller's favorite. | `favorites.py` |
| DELETE | `/me/favorites/<kind>/<entity_id>` | Unmark one of the caller's favorites. | `favorites.py` |
| POST | `/me/favorites/import` | Add many favorites at once: the Asset Library's one-time upload of the favorites it kept in the browser (localStorage). | `favorites.py` |
