---
name: assemblies-scope-decisions
description: "Assemblies epic (PIPELINE-2305) scope: no artist publish tool, previews by hand for dev only, no server-side previews"
metadata:
  node_type: memory
  type: project
  originSessionId: 3e3cebbf-2ec8-464f-bc89-65111759298b
  modified: 2026-12-10T16:35:04.597Z
---

Decided by the user on 2026-12-04 for assemblies in the asset database / Asset Library:

- No artist-facing publish tool (Maya UI / tool_publisher) for assemblies **built by us**: the `database_examples` scripts (`primitive_assembly/`, `primitive_assembly02/`, shared `examples/_assembly_layout.py`) are enough on our side. Publish tools (e.g. Vi's UE assembly creation, Dec 2026) belong to other developers; we only give them the API/client and advice.
- Advice given to Vi (2026-12-10) for name reservation: reserve = empty `assembly.assembly` row via `POST /asset-database/assemblies`, scoped per project (not per person; `created_by` informational); the tool stamps `assembly_id` + `assembly_uuid` + library + name + environment in the file and publishes by `assembly_id`; empty reservations reported after 30 days, deleted after 60 if unclaimed (never auto-deleted). `AssemblyClient.create/reserve` helper offered, on hold.
- Preview generation (`media_gen`, `usdz_preview`, `assembly_preview` light per-lookset GLBs) is only for development tests, run by hand: do not wire it into publishes.
- No server-side preview generation planned for now.

**Why:** scope of the epic; previews and publishing tooling are not needed for production yet.

**How to apply:** do not propose these as next steps or follow-ups; when listing pending work, leave them out. Recorded in `api_database/docs/ASSEMBLIES.md` section 7.

Related: [[steamroller-local-db-test-harness]], [[pipeline-library-disk-and-db-access]].
