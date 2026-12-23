# Asset Library — design spec (v1)

Scope of this iteration: the browsing/detail/preview experience — areas **A
(navigation)**, **B (asset drawer)** and **C (thumbnails)** — designed to serve
**both** run scenarios equally:

- **In-DCC** (Maya / Blender / Unreal): browse and reference/import into the scene.
- **Standalone** (Qt window, no DCC): browse and download.

Actions swap by host (Reference/Import vs Download); everything else is shared.
The host is already known via the `/ping` handshake and the top DCC pill.

This document is the reference for the build phases below. It records the locked
decisions and how each feature maps onto the existing Steamroller schema/API so
we don't re-derive it later.

---

## Locked decisions

| Topic | Decision |
|---|---|
| Scenarios | Both DCC and standalone; action bar is host-aware. |
| Import scope | **Progressive drill-down**: asset → (click) variants → (nested) representations/LODs. Loaded lazily per level. |
| Default action | The assembled USD of the latest `variant_version` (current behavior); deeper nodes target their own USD. |
| Favorites / Saved views | **Backend, per user.** Current user resolved through a pluggable `getCurrentUser()` seam (stubbed now; swapped for the coming auth service later). |
| Thumbnails | Uploaded during **publish**, stored on studio storage; the `path` is recorded in `resource` (`type='thumbnail'`). The **API serves the image bytes** from that path (the browser can't read filesystem paths). |
| Version compare | Metadata diff + resource diff (added/removed/changed paths). No visual/thumbnail diff yet. |
| Group headers | Collapsible, with per-group count. |

---

## A · Navigation

### Search
Field operators plus free text: `tag:hero`, `author:juan`, `type:prop`,
`library:x`. Hint chips show the available operators. Free text still matches
name / type / tags / paths as today.

### Filter rail
- **Quick access** at the top: `★ Favorites` and `◷ Recent` toggles.
- **Group by**: `None / Library / Type / Department / Project` → the grid splits
  into sections with collapsible headers and per-group counts.
- **Saved views**: named presets capturing `{filters, sort, group}`.
- Existing filters (Type / Status / Department / Tags) stay. Tags are live
  since migration 007; Department lights up once its backing lands. Within
  one filter the checked values are OR (any selected tag, type, status);
  different filters combine with AND.

### Grid
- Real thumbnails per asset (see C), with fallback to the current procedural
  glyph.
- Group headers when Group by ≠ None.
- Virtualized rendering (render-on-scroll) for large libraries.
- **Grid / List layout** (toolbar): the list is a table of the same rows
  (`render`: `row` / `table`), per asset an arrow opens the entry's variants
  as sub-rows (`variantRow`, filtered like per-variant cards). Columns drop
  with the center pane's width (`lw-m` / `lw-s` on `#grid`, ResizeObserver).
- **Show by asset or by variant** (Settings > Show): one card per entry
  (default variant) or one card per variant of every asset and assembly,
  unpublished ones included. A variant card is a copy of its entry with the
  variant's own versions / status / media (`browseRows`), so filters, Details,
  favorites and the batch bar work the same; see the package README
  "Show by variant". Per-variant assembly stats come from the catalog's
  `variant.stats` (api_database `_add_assembly_stats`); against an older API
  only the default's card has them.

### Persistence
Favorites and Saved views live in the backend, per user (see Backend additions).
The current user comes from `getCurrentUser()` — a seam that is stubbed today and
will delegate to the studio auth service when it exists. The UI and endpoints do
not hardcode identity.

---

## B · Asset drawer (drill-down)

The drawer is navigated by levels, revealing depth on click, matching the real
hierarchy `asset → variant → variant_version` with the model/look branches:

```
rockA  (asset)                         action: import assembled latest
  └─ ▸ default  (variant)              click to expand
       ├─ versions v001…v004
       └─ ▸ representations            click to expand
            ├─ model ▸ hero ▸ LOD 0/1/2
            └─ look  ▸ default ▸ hero…
  └─ ▸ red  (variant)
```

- Each node exposes its own action; the action targets **that node's** USD.
- The default (asset-level) action imports the assembled `variant_version` USD —
  the 90% case.
- Levels load lazily, mapping to existing endpoints:
  - `GET /assets/<id>/variants`
  - `GET /variants/<id>/versions` · `GET /variants/<id>/model`
  - `GET /models/<id>/representations` → representation versions → resources
  - or `GET /libraries/<library>/assets/<asset>/representation-tree` to fetch the whole
    structure in one round trip and expand without further requests.

Also in the drawer:
- **Extended metadata**: author, project, published_project, date, real size,
  status. (Requires widening the read-model — see Backend additions.)
- **Version history with compare**: select two versions → a panel shows the
  metadata diff (author/date/status/comment) and the resource diff (paths
  added/removed/changed).
- **Reveal in explorer** / copy path.

---

## C · Thumbnails

- The publish step uploads a thumbnail image to studio storage and registers it
  as a `resource` with `type='thumbnail'`, linked to the `variant_version` (and
  optionally per representation).
- The library read-model returns that thumbnail resource `path` per asset (latest
  version) instead of `null`.
- Because the browser cannot open a filesystem/share path, the **API serves the
  image**: `GET /asset-database/thumbnails/<resource_id>` streams the bytes from
  the studio-storage path recorded in `resource`. The card and the drawer preview
  use that URL.
- Turntables (image sequences) are a later extension of the same mechanism: a set
  of thumbnail resources scrubbed in the drawer preview.

No new table is needed for thumbnails — they reuse `resource`. What's new is the
publish-time upload and the image-serving route.

---

## Backend additions (for the build phases)

### Schema — migration ≈ 009
- `user.user_favorite (id, uuid, user_id FK → user.user, asset_id FK → asset.asset, created_at)` — `UNIQUE(user_id, asset_id)`.
- `user.saved_view (id, uuid, user_id FK → user.user, name, config JSONB, created_at, updated_at)` — `config = {filters, sort, group}`.

(Thumbnails need no schema change — `resource.type='thumbnail'` convention.)

### Endpoints
- Favorites: `GET/POST/DELETE /asset-database/users/<id>/favorites`.
- Saved views: `GET/POST/PUT/DELETE /asset-database/users/<id>/saved-views`.
- Thumbnail image: `GET /asset-database/thumbnails/<resource_id>` (streams bytes).
- Extend `library_catalog` to also return `thumbnail`, `size` and `project` per
  asset (widen the SQL; the values already exist in `resource` / version rows).

### Current-user seam
A single `getCurrentUser()` resolver, isolated so it can be re-pointed at the
auth service without touching the UI or the favorites/saved-view endpoints.

---

## Build phasing

- **Phase 1 — frontend only**: search operators, group-by, saved-views UI,
  favorites UI, reveal-in-explorer, host-aware action polish.
- **Phase 2 — existing API**: drill-down drawer, extended metadata, version
  compare.
- **Phase 3 — publish + route**: real thumbnails (and later turntables).
- **Cross-cutting backend**: migration 009 + favorites/saved-view endpoints; can
  land alongside Phase 1's UI. Thumbnail route + read-model widening lands with
  Phase 3.

---

## Production hardening (status)

Reviewed 2026-07-14. Done now:

- **HTML escaping (`esc()`)** — every DB/API string entering `innerHTML` is
  escaped; rule for new features: catalog/bridge data never goes into a
  template raw.
- **Media allowlist** — `GET /media/<id>` only serves files under
  `MEDIA_ROOTS` (realpath-checked, default `/assets` + dev_media) and only
  preview types (png/jpg/webp/glb/gltf/mp4). Refuses anything else with 403.
- **Orphan-timeout handling** — if the DCC main thread is busy past the bridge
  timeout, the request returns 202/`pending` and the UI says "still
  processing, don't retry" (prevents duplicate imports).
- **Bridge lifecycle** — Maya panel close stops its bridge (no ghost DCCs);
  Blender/Unreal register `atexit` cleanup.
- **Polling hygiene** — DCC discovery pauses while the tab is hidden.
- **Smoke test** — `tests/smoke_api.py` validates the catalog/media/drilldown
  contract after every API rebuild.

**Authentication/authorization — DONE (PIPELINE-2277).** SRA token, per-project
roles viewer / publisher / supervisor / admin enforced by the API
(`api_database/docs/ops/PERMISSIONS.md`); the page's side is in the package
README "Roles: artist and supervisor". The original requirements, kept for
reference:

- Token validation in a Quart `before_request` (one place, all endpoints).
- Roles, not just login: `read` (catalog/media/composition — all the library
  needs), `write` (publish), `admin` (deletes/cascade, resource edits).
- The bridge injects the token via `STAGE_ENV`; the UI sends it as a header;
  `getCurrentUser()` seam connects favorites/saved views.
- Tighten CORS from `*` to the bridge port range + the central UI origin.

Deferred with explicit triggers:

- **Async job model for imports/downloads** — required the moment the
  NextCloud acquire lib lands (agree its contract as `start/status`, not a
  blocking call). UI then polls progress instead of a single request.
- **Server-side search/pagination** — when the catalog passes ~1,000 entries
  or the payload ~2MB; the read-model already paginates, the UI must adopt it
  and load full version history lazily.
- **Schema constraints (migration 008+)** — CHECK/enum on `resource.type`
  (the 'gld' typo proved the need) and an explicit default-variant flag
  instead of the 'default' name convention.

## Out of scope for v1 (parked)

- Areas D (import options / drag-and-drop; multi-select exists only for batch
  project links), E (metadata editing beyond the supervisor Curate panel),
  F (collaboration/"who uses this"), G (keyboard shortcuts / settings / theme).
- Visual/thumbnail diff in compare.
- Embedded USD (Hydra) viewer.
- Migration 008 fields (tags/department) are assumed to arrive independently;
  the UI already renders them empty until then.
