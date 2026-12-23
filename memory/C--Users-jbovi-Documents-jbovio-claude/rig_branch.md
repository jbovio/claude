---
name: rig-branch
description: "Minimal RIG branch (representation.rig 1:1 variant -> rig_version -> resources) + variant_version_rig_version_link + optional rig_version_id on assembly items; migration 007 + publish_rig built 2026-07-07, pending user apply"
metadata: 
  node_type: memory
  type: project
  originSessionId: 02b001c7-0e9f-43e0-ad55-e7d9f76368d1
---

RIG branch built 2026-07-07 (triggered by [[assembly-system]]: members may or may not have a rig). Before this, rig did NOT exist in the schema — only announced in 003's comment.

Structure (`migrations/007_rig.sql`, run AFTER 006):
- `representation.rig` (UNIQUE variant_id — 0..1 per variant, mirror of model head; NO representations level, rig files are resources of rig_version).
- `version.rig_version` (+ published_project_id guard rig→variant→asset_project) + `resource.rig_version_resource`.
- `version.variant_version_rig_version_link` (UNIQUE variant_version_id, carry-forward snapshot like the model link). `_write_composition` now handles model + rig + looks; model/look publishes carry the rig forward automatically and return rig_version_id in composition.
- `ALTER version.assembly_variant_item ADD rig_version_id` NULLABLE + re-created check_assembly_item_consistency incl. rig chain.

Server: RigRepository / RigVersionRepository / VariantVersionRigVersionRepository / RigVersionResourceRepository; publish_service.publish_rig (bumps variant_version, variant_resources required) + validate_rig; POST /asset-database/publish/rig + /rig/validate. Assembly item spec: rig_version_id, or rig_version number, or omitted → latest IF member has rig branch else NULL; items expanded + where-used include rig_version.

Client: PublishClient.publish_rig/validate_rig; publish_assembly_verify checks pinned rig_version; AssemblyClient.where_used(rig_version_id=). Examples assembly/001+002 print rig ('-' when none).

Also fixed: reset_test_data.sql + reset_test_data_service.py truncate lists now include assembly.* (not reached by CASCADE) + rig tables ([[reset-database-endpoint]], [[reference-data-seed]]).

Future (noted in 003): model_version <-> rig_version compatibility links.
Pending: user applies 006 + 007 + docker rebuild ([[runs-docker-db-himself]]).
