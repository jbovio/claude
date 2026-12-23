# Storage volumes

How the published files reach the API container, why that matters, and how to
check it. Read this when thumbnails or GLB previews fail, when a new library is
created, or when the stack moves to another host.

## Why the API needs the storage at all

The database stores **paths, not files**. A `resource.resource.path` is
relative to the root of the library the version was published to
(`library.library.root_path`). Two places need the real file:

- `GET /asset-database/media/<resource_id>` (`app/routes/media.py`) streams
  thumbnails, GLB/glTF previews and MP4s to the asset-library web UI, which
  cannot open share paths itself.
- `GET /asset-database/health/volumes` (`app/routes/health.py`) verifies that
  every library root and a sample of the newest published files are readable.

Everything else (publishes, queries, the Python client) works without the
storage mounted: the pipeline tools read and write the files through Nextcloud
on their own machines.

## How a path is resolved

```
full path (inside the container) = library.root_path + "/" + resource.path
```

`_join_root()` in `media.py` tolerates a `resource.path` that already carries
the root (`assets/x.usd` and `/assets/x.usd` under root `/assets` are the same)
and passes OS-absolute paths (`D:\...`, `\\server\...`, legacy rows) through
untouched. Only files under an allowed root are served: the library roots from
the database plus the comma-separated `MEDIA_ROOTS` env var (default
`/assets,/usr/src/assetDatabase/dev_media`), and only preview types (`.png
.jpg .jpeg .webp .glb .gltf .usdz .mp4`; `.usdz` is the preview package
`asset_library/usdz_preview.py` writes next to a version's USD — a published
`.usd` is never served). `resource.resource` is writable by the whole
pipeline, so this allow-list is what keeps the route from becoming an
arbitrary-file reader.

Consequence: **a library's `root_path` is a container path**, and Docker
Compose must mount the matching share exactly there. The path must start with
`/` (relative roots resolve against the container's cwd and the health check
flags them with `relative: true`).

## Current mapping (DOCKER-02, as declared in `docker-compose.yml`)

| Host mount | Container path | Libraries with that `root_path` | What it is |
|---|---|---|---|
| `/mnt/nc2-steamroller` | `/steamroller` | `steamroller`, `test_library_1..4` | The "steamroller" Nextcloud folder (`Editorial_Testing/`, `publish/`) |
| `/mnt/nc2-steamroller` | `/assets` | none (default `MEDIA_ROOTS` entry) | Same folder, kept so legacy `/assets/...` rows keep resolving |
| `/mnt/nc2-pipeline` | `/pipeline` | `pipeline` | The "Pipeline" Nextcloud folder, its own group folder, NOT inside nc2-steamroller |

All three are `:ro`. For local development the commented line mounts
`D:/Nextcloud/Pipeline:/pipeline:ro` at the same container path, so the same
database rows resolve on a workstation.

The same database, the same `root_path` values, different host mounts per site
is exactly the multi-site model described in `docs/MULTI_SITE_STORAGE.md`.

### Host side (what is known, 2026-11-06)
- **IT** mounts the Nextcloud shares on the host (`/mnt/nc2-steamroller`,
  `/mnt/nc2-pipeline`) and grants the access. The mounts survive a reboot.
  A new share, or a permission problem on an existing one, is a request to IT;
  the pipeline team only edits the `volumes:` lines of the compose file.
- Komodo deploys the Stacks from the git repo, so the `docker-compose.yml` in
  this repository **is** the one that runs: there is no second copy of the
  volume lines ([DEPLOY_KOMODO.md](DEPLOY_KOMODO.md)).
- Health check on 2026-11-06: every library root of both Stacks was `ok` and
  `is_mount: true`; the three sampled production-style files on DEV were found.

Still unknown: how IT mounts them (Nextcloud client, davfs, a re-exported
share) and which host user owns the files. Ask IT once and write it here, it
is the first thing to know when `permission denied` appears.

## Health check

```bash
# 200 when every library root is reachable and no sampled file is missing; 503 otherwise
curl -s http://10.100.0.43:82/asset-database/health/volumes | python -m json.tool
# fewer samples, no directory listings
curl -s "http://10.100.0.43:82/asset-database/health/volumes?sample=5&list=0"
```

What the report holds:

| Key | Meaning |
|---|---|
| `database.connected` vs `database.env`, `matches_env` | the database the server is really on vs what `.env` asked for |
| `media_roots[]` | the fixed `MEDIA_ROOTS` entries; never fail the check (`/assets` is expected to be absent in local dev) |
| `libraries[]` | every `library.root_path`: `exists`, `is_dir`, `is_mount`, `readable`, `entries`, `ok`, `note`, `relative`, `listing` |
| `resources` | the newest published files (`sample`, default 25, max 200) resolved like `media.py` does: `found`, `missing`, `missing_examples` |

`listing` (first `list` names, default 50, folders end with `/`) shows what a
mount holds without a shell on the host. The endpoint is read-only, public in
every `AUTH_MODE`, and cheap: safe to poll from Komodo or an uptime monitor.
The same report is logged once at startup.

Without the API: `python -m app.volume_check /assets /usr/src/assetDatabase`
from inside the container probes paths with the same logic.

## Diagnosis

| `note` / symptom | Cause | Fix |
|---|---|---|
| `does not exist inside the container (missing mount?)` | the share is not mounted on the host, or compose does not mount it at that container path | mount on the host, check the `volumes:` lines, `docker compose up -d` |
| `exists but is not a directory` | `root_path` points at a file, or the mount failed and left a placeholder | fix the row or the mount |
| `permission denied (container user vs host ownership?)` | the files are owned by a host user the container's uid cannot read | fix ownership / mode on the host, or run the service with a matching uid |
| `is_mount: false` on a root that should be a share | the directory exists on the host disk but the share did not mount: the API sees an **empty local folder** | remount; check `entries` |
| `relative: true` | `root_path` has no leading `/` | update `library.library.root_path` |
| `resources.missing > 0`, libraries `ok` | the record arrived before the file (sync lag between sites) or files were moved | see `MULTI_SITE_STORAGE.md` section 5; check `missing_examples` |
| `media/<id>` 404 but the file exists | the resolved path is outside every allowed root, or the extension is not a preview type | check `root_path` and `MEDIA_ROOTS` |

## Procedures

**Create a new library**
1. Decide its container root (`/<name>`), create the row with that
   `root_path`.
2. Add the matching `- <host share>:/<name>:ro` line to `docker-compose.yml`
   (and to Komodo if it holds its own copy), redeploy.
3. Allow the projects that will publish into it: `assign_project.sql`
   ([PERMISSIONS.md](PERMISSIONS.md), library rule).
4. Check `health/volumes`: the new library appears with `ok: true`.

**Move the stack to another host / add a site**
Mount the shares at any host path, keep the **container** paths identical,
redeploy, check `health/volumes`. The database rows do not change.

**Rename or move a share on the host**
Only the left side of the `volumes:` line changes. Never change `root_path` to
follow a host path: every `resource.path` under that library is relative to it.
