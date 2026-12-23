# Multi-site storage: one database, one storage mirror per site

> Design note for the team. Covers the case where a second studio (e.g. France)
> collaborates with the main studio (Florida) on the same asset catalog.
> Status: proposal, nothing here is implemented yet.

---

## 1. Decision in one sentence

**One PostgreSQL, one API, one logical library root, N physical mirrors of the
storage, one per site.** The database never learns about sites. Each site maps
the logical root to its local copy and a sync tool keeps the copies identical.

```
               Florida                                  France
   +--------------------------+              +--------------------------+
   | workstations (DCCs)      |              | workstations (DCCs)      |
   |  SRS_PATH_MAP            |              |  SRS_PATH_MAP            |
   |   /assets=>S:/assets     |              |   /assets=>N:/assets     |
   +------+-----------+-------+              +------+-----------+-------+
          | files     | HTTP (VPN)                  | files     | HTTP (VPN)
          v           v                             v           |
   +------------+  +--------------+          +------------+     |
   | storage FL |  | api_database |<---------| storage FR |     |
   |  /assets   |<-| + PostgreSQL |          |  /assets   |     |
   +-----^------+  +--------------+          +-----^------+     |
         |            (media mount: FL copy)       |            |
         +--------------- bidirectional sync ------+<-----------+
                     (Resilio / Syncthing / rsync)
```

## 2. Why this works with the current code

- **Paths are relative.** `resource.path` is always relative to
  `library.root_path` (`/assets` in production). Nothing in the DB is a Windows
  drive letter or a site-specific mount. See `MATERIALS_AND_TEXTURES.md`.
- **Published files are immutable and versioned.** Every publish writes a new
  path (`.../model/proxy/v003/payload.usd`, `cube_default_v012.usd`). A file is
  never rewritten in place, so a bidirectional sync has **no conflicts**: the two
  mirrors only ever add files, they never fight over the same one.
- **Per-site path mapping already exists.** `asset_library`'s `srs_resolve`
  layer rewrites catalog paths with `SRS_PATH_MAP=/assets=>S:/assets` before a
  DCC opens them (`srs_resolve/acquire_storage.py`). Each site sets its own value.
- **The API only needs ONE mount.** `routes/media.py` serves thumbnails/previews
  from `root_path + resource.path` inside the container. It keeps reading the
  Florida copy. Remote users fetch small media over the VPN, which is fine.

## 3. What each site configures

| Item | Florida | France |
|---|---|---|
| `API_BASE_URL` | `http://10.100.0.43:81` | same (over VPN) |
| Physical mirror | `S:\assets` (or `/mnt/nc2-steamroller`) | `N:\assets` (local NAS) |
| `SRS_PATH_MAP` | `/assets=>S:/assets` | `/assets=>N:/assets` |
| Publish tools write to | local mirror | local mirror |
| Sync agent | yes | yes |

The DB row for a publish is created the moment the publish call succeeds, at
whichever site the artist is. The bytes land on the local mirror first and reach
the other site when the sync agent moves them.

## 4. How the mirrors are kept in sync

Requirements: bidirectional, continuous (not nightly), WAN-friendly (resume,
delta/compression), runs unattended, and ignores work-in-progress folders so
only the published tree travels.

| Option | Fit | Notes |
|---|---|---|
| **Resilio Connect** | best | Commercial, built for studio WAN sync, P2P, bandwidth scheduling, selective sync, central console. Licensed per agent. |
| **Syncthing** | good | Free, P2P, bidirectional, versioned-file friendly. No central console; needs a service account on each NAS and `.stignore` for WIP. Good fit for two sites. |
| `rsync` / `lsyncd` | ok | Free, one direction per daemon, so run one FL->FR and one FR->FL. Simple, but weak at resuming partial large files. |
| `rclone` against Nextcloud | ok | If France also runs Nextcloud: `rclone bisync` between the two servers over WebDAV. Slower for many small files. |
| Nextcloud federated shares | weak | Works for browsing, not for a DCC mount; large binaries go through PHP. |
| Mount Florida over the VPN | no | Zero setup but every texture read crosses the Atlantic. Consulting only. |

Recommendation: **Syncthing to start** (zero license cost, proves the flow),
**Resilio Connect if the volume or the number of sites grows.** Both are swapped
without touching the DB or the pipeline: the mirror layout is the same.

Sync only the published trees (`/assets/<library>/assets/...`). Keep scratch,
renders and caches out of the mirror or in explicit ignore patterns.

Bandwidth: a single shading publish with 4K UDIM sets is easily 1 to 5 GB. On a
200 Mbit/s link that is 1 to 4 minutes per publish; on 1 Gbit/s under a minute.
Size the link from the expected daily publish volume, not from the catalog size.

## 5. The one real gap: the record arrives before the file

Florida publishes v004 at 10:00. The DB says v004 exists at 10:00:01. France sees
v004 in the asset library immediately, but the bytes arrive at 10:04. Clicking
Reference in between fails with "file not found".

Mitigations, cheapest first:

1. **Client-side availability check (do first).** In `acquire_storage.acquire`,
   after the path mapping, if the file does not exist locally return a clear
   error ("v004 is still transferring from the other site") instead of letting
   the DCC fail. The asset library can grey out versions whose files are not yet
   local. No API change.
2. **Prioritise the just-published files.** Both Syncthing and Resilio pick up
   new files within seconds; the window is transfer time, not detection time.
   Scheduling bulk transfers at night and leaving daytime bandwidth for publishes
   shrinks the window.
3. **Replica tracking in the DB (only if 1 and 2 are not enough).** A
   `storage.site` table and a `storage.resource_replica(resource_id, site_id,
   arrived_at)` table, filled by a small agent at each site that watches the
   mirror and POSTs arrivals. Then the API can answer "where is v004 available"
   and the UI can show per-site status. This is a new migration and a new route;
   defer until the simple check proves insufficient.

## 6. Rules the pipeline must keep for this to stay simple

- Never edit a published file in place. New content = new version = new path.
- Never store an absolute or site-specific path in `resource.path`.
- One `library.root_path` per library, identical on every mirror. Do not create
  "France" libraries to work around sync; that fragments the catalog.
- Every site publishes through the same API with its own authenticated identity
  (the auth layer being integrated should carry the site, for audit).
- `next_version` must be computed atomically server-side (`SELECT ... FOR UPDATE`
  or a unique `(parent_id, version)` constraint) once two sites publish the same
  asset. Today it is read-then-insert.

## 7. Rollout

1. France mounts a local NAS with the same logical layout (`/assets/...`) and
   sets `SRS_PATH_MAP`. Initial seed of the mirror by shipping a disk or one bulk
   transfer.
2. Sync agent on both NAS, bidirectional, published tree only. Verify with a
   test publish from each side.
3. Availability check in `acquire_storage` (section 5.1) and greyed-out
   not-yet-local versions in the asset library.
4. Atomic `next_version` migration.
5. Measure API latency from France for a week. Only if browsing is painful,
   consider a read replica + local API instance there.

## 8. Sharing only some libraries

The sync unit matches the catalog unit: a `library` is one `root_path`, i.e. one
folder tree. To share 2 of 10 libraries with another site, only those two folders
are configured as shared folders in the sync agent. The other eight never leave
the main site. The database stays one and unchanged, with all ten registered.

What this does NOT filter is metadata. The DB has no per-library permissions, so
a remote site that can call the API sees the whole catalog even when it only
holds two trees. Three layers, cheapest first:

1. **Client filter.** The asset library shows only the libraries configured for
   that site. Convenience, not security.
2. **Library ACL in the auth layer (the real fix).** Each user or studio carries
   a list of allowed libraries; the API filters reads and rejects publishes
   outside it. Ask for this while the auth integration is being designed.
3. **Local availability check** (section 5.1) covers both "not arrived yet" and
   "will never arrive here".

Shared libraries must be self-contained: an assembly or shot in a shared library
that references assets in a non-shared library gives the remote site a USD with
missing dependencies. Audit cross-library references before choosing which
libraries to share, and either share the dependency too or do not share that
library.

The reverse works the same way: the remote site can own a library whose
`root_path` exists only on its NAS, registered in the same DB. The main site sees
it in the catalog without local files unless that folder is also synced back.

## 9. Open decisions

- Which sync product (license budget decides between Syncthing and Resilio).
- Link size between the sites, from the expected daily publish volume.
- Whether France also gets a Nextcloud instance (affects option 4 only).
- Does the auth layer expose a site/studio claim the API can log.
