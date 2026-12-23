# Favorites: per user, in the asset database

Status: **built** (PIPELINE-2317), waiting for migration 012 and the API
deploy on the sandbox / production. Until then the Asset Library keeps
favorites in the browser (`localStorage`, `srsAssetLib.favorites`): per
machine and per browser profile, lost when the profile is cleared, and not
shared between a standalone browser and a DCC panel. This moves them to the
database, per user, as `docs/DESIGN.md` of asset_library planned
("Favorites / Saved views: backend, per user").

## Decisions

1. **Granularity: per entry** (an asset or an assembly), as the UI did; in
   "Show: Variants" the heart of any variant card marks its entry. Per
   variant would need other tables (see 7).
2. **Favorites the user can no longer see** (a project link removed, a library
   hidden) keep their row and are left out of `GET` while hidden, so they come
   back when the access does.
3. **Saved views** use the same per-user pattern, in a later migration.

## 1. Schema (migration `012_user_favorites.sql`)

Two link tables, one per entity, like the tags of 007 (`asset.asset_tag` /
`assembly.assembly_tag`): real foreign keys, so a deleted asset / assembly or
user drops its favorites by itself (`ON DELETE CASCADE`, also through
`delete_asset_cascade`).

```sql
CREATE TABLE IF NOT EXISTS "user".user_favorite_asset (
    user_id    integer NOT NULL,
    asset_id   integer NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT user_favorite_asset_pkey PRIMARY KEY (user_id, asset_id),
    CONSTRAINT user_favorite_asset_user_id_fkey  FOREIGN KEY (user_id)  REFERENCES "user"."user"(id)  ON DELETE CASCADE,
    CONSTRAINT user_favorite_asset_asset_id_fkey FOREIGN KEY (asset_id) REFERENCES asset.asset(id)    ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS user_favorite_asset_asset_id_idx ON "user".user_favorite_asset (asset_id);
-- "user".user_favorite_assembly: the same with assembly_id -> assembly.assembly(id)
```

- **Convention exception** (as the tag links): a row is created or deleted,
  never updated, and the user is the owner, so `created_at` only: no
  `updated_at`, `created_by` or `modified_by`. Noted in the migration header.
- The `(asset_id)` index serves the cascade and a future "how many users have
  it as favorite".
- Idempotent, ASCII-only, applied by hand like every migration. The API
  answers `503` on the favorites routes while the tables are missing (the
  pattern of the tags before 007), and the page keeps using `localStorage`.

## 2. Routes (`app/routes/favorites.py`)

All of them are the caller's own favorites: the user comes from the SRA token
(`authz.request_access().user_id`), never from the URL. Without a user (auth
off, no token, an email not in `"user"."user"`) they answer `401 {"error": "no user"}`.

| Route | What |
|---|---|
| `GET /asset-database/me/favorites` | `{"assets": [id, ...], "assemblies": [id, ...]}`, newest first. With `AUTHZ_MODE=enforce` only the ones the caller may still see (`authz.visible_roots`). |
| `PUT /asset-database/me/favorites/<assets\|assemblies>/<id>` | Mark it. Idempotent (`ON CONFLICT DO NOTHING`), `200 {"favorite": true}`. Needs `viewer` on the entity (`authz.require_scope(kind, id, 'viewer')`); `404` if it does not exist. |
| `DELETE /asset-database/me/favorites/<assets\|assemblies>/<id>` | Unmark it. Idempotent, `200 {"favorite": false}`. No visibility check: you can always remove your own. |
| `POST /asset-database/me/favorites/import` | Body `{"assets": [...], "assemblies": [...]}`: the one-time upload of the browser's `localStorage` favorites. Adds the ones that exist and the caller may see, one transaction; `{"added": n, "skipped": [{"kind", "id", "reason"}]}`. At most 1000 ids. |

- **View as** (`X-View-As`, admins): `GET` answers the target user's
  favorites; `PUT` / `DELETE` / `POST` are already refused with `403` by
  `authz._view_as` (read-only), nothing to add.
- The kind in the path is `assets` / `assemblies`, the same words as the
  entity routes and the page's `kindPath()`.
- SQL in `core_database/repositories/user/favorites_repo.py` (all SQL lives in
  `core_database`, so the deploy needs `docker compose up --build`).
- Docstrings on every handler, then `python docs/tools/gen_routes_md.py`.

The catalog (`GET /library/assets`) is **not** changed: favorites are a small
separate request, a heart toggles without reloading the catalog, and the
catalog's SQL and statement budget stay as they are.

## 3. Asset Library (page)

- **Load**: after `/me`, when it has a `user_id`, `GET /me/favorites` fills
  `FAVS` with the page's entry ids (`'12'` for an asset, `'asm-3'` for an
  assembly). `isFav()`, the Favorites filter and its count do not change.
- **Toggle**: optimistic: the heart changes at once, then `PUT` / `DELETE`;
  on an error it goes back and the status bar says why.
- **First run per user**: if `localStorage` has favorites and
  `srsAssetLib.favoritesImported.<user_id>` is not set, `POST .../import` with
  them, then set that flag. After that `localStorage` is only a cache.
- **Fallback**: no user, `401`, `503` (tables missing) or an older API
  (`404`): favorites stay in `localStorage` exactly as today.
- **View as**: the hearts show the target user's favorites and are disabled.
- Tooltip "Only your favorites (kept on this computer)" becomes "(saved in
  your account)" when they come from the API.

No change in `client_database`: nothing in the pipeline reads favorites. A
`FavoriteClient` can be added if a DCC tool ever needs them.

## 4. Tests

- `test/test_favorites.py` (unittest, fake repo like `test_tags.py`): no user
  -> 401; `PUT` twice -> one row; `PUT` on a hidden entity -> 403 in enforce;
  missing entity -> 404; `DELETE` of a row that is not there -> 200; `GET`
  leaves out hidden ones in enforce, keeps them in log / off; import skips
  missing / hidden ids and caps the list; view-as write -> 403.
- Migration: apply 012 twice on the local PG18 harness (idempotent), delete an
  asset -> its favorite rows are gone.
- Page, against the sandbox: mark / unmark, reload, open from another browser
  profile, the first-run import, the fallback with the API down.

## 5. Rollout

1. Apply `012_user_favorites.sql` on the sandbox (by hand), then production.
2. Deploy the API (`docker compose up --build`).
3. Release asset_library. Each step works without the next: the page falls
   back to `localStorage`, the API answers 503 without the tables.

## 6. Work

| Piece | Where |
|---|---|
| Migration + `_support_012/rollback.sql` | `core_database/migrations/` |
| Repository | `core_database/repositories/user/favorites_repo.py` |
| Routes + blueprint registration | `app/routes/favorites.py` |
| Tests | `test/test_favorites.py` |
| Docs | `docs/ROUTES.md` (generated), this file -> status "built" |
| Page | `asset-library.html` (`FAVS` load / toggle / import), README "Favorites" |

## 7. Later

- **Per variant**: `"user".user_favorite_variant (user_id, variant_id)` and its
  assembly twin, next to the per-entry tables; the page's "Show: Variants"
  heart would then mark the variant.
- **Saved views**: `"user".saved_view (id, uuid, user_id, name, config jsonb,
  created_at, updated_at)`, `config = {filters, sort, group, browse}`, routes
  under `/asset-database/me/saved-views`.
