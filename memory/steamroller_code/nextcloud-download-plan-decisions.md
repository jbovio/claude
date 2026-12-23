---
name: nextcloud-download-plan-decisions
description: Decisions (2026-12-04) for on-demand asset downloads via client_nextcloud in asset_library; client_nextcloud is owned by another dev
metadata:
  node_type: memory
  type: project
  originSessionId: 03e74525-37e9-4276-a291-11803545a5dd
  modified: 2026-12-04T15:19:40.278Z
---

User decisions on 2026-12-04, while planning asset-file downloads from the asset library (no Jira ticket yet; to be created after the plan is reviewed):

- Nextcloud is the source of truth. Workstations are only partly synced and must fetch missing files on demand. Storage must stay swappable (another service may replace or join Nextcloud).
- The DB holds the relative `resource.path`. The local root comes from the library (`library.root_path`) plus a per-workstation mapping, because users can put their Nextcloud folder on another drive.
- USD dependencies should preferably be relative.
- Scope: downloads only (no publish upload, for now).
- Cache validity: if the file exists, it is good (published files are immutable). No checksums.
- `client_nextcloud` (rez package, `D:\steamroller_pipeline\packages\steamroller\client_nextcloud`) belongs to another programmer. NEVER change it without the owner reviewing first. Collect requests for the owner instead (for example, streaming downloads to disk: `download_file` still buffers the whole body in memory).
- This workstation's Nextcloud desktop client runs in virtual-files mode (`wincfapi`), with `localPath=D:/Nextcloud/` and `targetPath=/`, read from `%APPDATA%\Nextcloud\nextcloud.cfg`.

**Why:** these facts shape the provider / resolver design and are not in the code.
**How to apply:** design around the `srs_resolve` acquirer registry in asset_library. Do not edit client_nextcloud. Detect the local root from nextcloud.cfg, with an override.

Related: [[pipeline-library-disk-and-db-access]], [[steamroller-packages-claude-md]].
