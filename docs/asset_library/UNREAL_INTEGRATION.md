# Managed Unreal integration — Phase 1

This document covers Unreal-specific additions to Asset Library. README.md and
SETUP_STEPS.md remain the versions supplied by main, including the MaterialX/USDZ
preview workflow. The new preview modules under web/js and their supporting
vendor resources are retained; the managed import extension does not replace them.

## Required plugins and engine targets

Install all five matching plugin folders under `<Project>/Plugins`:

| Plugin | Responsibility |
| --- | --- |
| AssetVersioning | Asset Library entry points, managed handles, tracker switching, source metadata and focused logs. |
| SteamrollerManagedAssetServices | Provider registry, bounded import scheduling, worker/editor dispatch and Saved workspace retention. |
| SteamrollerNextcloudProvider | Published-path mapping, local availability and hydration through the desktop sync folder. |
| SteamrollerUsdImportProvider | Geometry and MaterialX import, graph validation, native resource caching and scratch ownership. |
| SteamrollerOpenAssetIOBridge | Metadata and compatible-look queries through the studio OpenAssetIO manager. |

These sources target **UE 5.7 and UE 5.8**. Compile and test separately in each
installed engine; this handoff is not a claim that both native builds have been
verified here. Required engine plugins are listed in the .uplugin descriptors,
including Python Script Plugin, USD Importer and Editor Scripting Utilities.

Use the bounded-queue revisions included in the accompanying plugin package.
They expose the C++ UAssetLibraryIntegration methods GetImportJobs and CancelImport
as `unreal.AssetLibraryIntegration.get_import_jobs()` and `cancel_import()`.
They also include StartManagedImportTasks on the import subsystem. An older
plugin revision is insufficient even if its asset-library tab can open.

## Installation and launch

1. Close Unreal, install the matching five plugin folders, regenerate project
   files when needed, and build the editor target with the intended UE version.
2. Restart the editor. Do not rely on Live Coding to introduce reflected Python APIs.
3. Launch with the studio Rez environment providing asset_library, client_database,
   OpenAssetIO and lib_openassetio. OpenAssetIO binaries must match that engine's
   embedded Python ABI. The manager and catalog must query the same database.
4. Configure Nextcloud in Project Settings > Steamroller. Plugin defaults are
   D:/Nextcloud, empty Manifest Prefix and empty Sync Subfolder. Saved project
   overrides take precedence; change them deliberately for other sync layouts.
5. Open the Asset Library toolbar tab or run:

```python
from steamroller.tools.asset_library import stage_unreal
stage_unreal.launch()
```

If `unreal.AssetLibraryIntegration` is absent, the native AssetVersioningEditor
module is not available in the running editor. Inspect compile/module-load errors,
plugin enablement and installation location; installing the Rez package alone
cannot create this Unreal class. Rebuild/restart before retrying. If the class
exists but get_import_jobs or cancel_import is missing, install matching queue APIs.

A quick capability check in Unreal's Python console:

```python
import unreal
bridge = getattr(unreal, "AssetLibraryIntegration", None)
print("Managed bridge:", bridge is not None)
print("Queue:", bool(bridge and hasattr(bridge, "get_import_jobs")))
print("Cancel:", bool(bridge and hasattr(bridge, "cancel_import")))
```

## Preview selection versus import selection

The shared **Variant** selector remains the authority for the asset variant. It
updates catalog versions, preview information and the managed request together.
The managed panel does not add another Variant selector. Its request/remount key
includes the variant, so changing variants with the same version number cannot
leave the earlier variant's managed panel active.

The shared **Representation/Look** controls change preview media. They remain
available in Unreal, marked Preview, with preview-only tooltips/accessible names.
They may show baked GLB, USDZ or MaterialX preview representations, whose names
and available versions need not equal the model/look records accepted by import.
They never submit or change an Unreal import selection.

The managed panel uses **Import Version**, **Import Representation** and **Import
Look** labels. Import Version is pinned to the selected catalog release; it is not
an independent latest selector. Import controls query exact model-compatible
published choices and submit only through the managed plugins. The chosen import
look is not automatically inferred from preview dropdowns. This distinction is
intentional: a preview is not proof of native importer compatibility.

Thus Variant is shared; preview and import representation/look remain separate,
explicitly named controls. This does not claim a single synchronized set of
preview/import selectors. Native editor visual verification is still required.

## Workflow and queue

Select an asset and numbered version, then choose its import representation/look
and click Import. If no look is published, the model can use Unreal's default
surface material. Broken/incompatible published looks remain actionable errors.

The docked queue separates active, waiting and finished jobs and uses batched
status polling. Waiting jobs can cancel; active preparation/native imports are
not forcibly interrupted. Plugin services own admission, duplicate reuse and
execution. Expired history is unknown and must not automatically start another import.

After import succeeds, place the managed handle from /Game/ManagedAssets and
use its Asset Tracker for scene version/look changes. Detailed errors are in the
plugin's Show Logs file. Published sources stay unchanged; prepared copies and
native resource validation belong to the source/import providers.

The accompanying plugin bundle includes the MC2 material compatibility review
(wrapped HSV hue, the tested local-position correction, image-driven opacity
masks and source-colour settings). Corrected look records use a separate MC2
namespace; old records remain available to existing scenes. See the USD Import
Provider README and the bundle's material review for supported graph boundaries.

The import queue has one shared **Open Log** action in its footer, separated from
the scrolling job history. **Cancel Waiting Import** sits on its own action row;
neither button is part of the elapsed-time text. The Open Log action uses the
selected Unreal bridge and its fixed native log location, never a path supplied
by a web page.

Phase 1 does not include assemblies, sequence versioning, publishing, skeletal
import or raw USD reference/copy into Unreal. Those exclusions do not remove
shared catalog, permissions, sharing or other DCC behavior.

## Source/module ownership

Paths are relative to python/steamroller/tools/asset_library/ unless stated.

| Module | Responsibility |
| --- | --- |
| bridge_core.py | Shared HTTP transport, origin checks, authentication, discovery, static serving and dispatch. |
| managed_http.py | Opt-in /managed envelope handling and error boundary, without Unreal imports. |
| managed_bridge.py | Allowed metadata queries, concrete selection validation and supported fields. |
| stage_unreal.py | Managed adapter, editor-thread dispatch, heartbeat snapshot and tab/server lifecycle. |
| unreal_menu.py | Optional Python toolbar/menu helpers. |
| web/extensions/managed-unreal.js | Import choices, current-intent protection and queue submission. |
| web/extensions/managed-queue.js | Docked status display, bounded UI history, batched polling and cancellation. |
| web/extensions/unreal-safe-select.js | Managed Unreal browser select-popup compatibility and layout preservation. |
| web/js/ | Main's MaterialX/USDZ preview modules; retained as the shared preview implementation. |
| web/asset-library.html | Shared UI and small host hooks; catalog/access/sharing remain host-neutral. |

Maya, Blender, standalone, source resolvers and preview-generation modules remain
main's implementations. Managed Unreal opts out of generic raw import and uses
plugin-owned services. HTTP heartbeat reads a scene-name snapshot; it does not
query Unreal objects from its worker thread. Editor operations cross the dispatcher.

## Static resource delivery

The local server strips URL query parameters before resolving a static resource,
checks containment with commonpath and supports these routes:

| Route | Cache-Control |
| --- | --- |
| /vendor/ | max-age=86400 |
| /js/ | no-cache |
| /extensions/ | no-store |

Keep /js/ revalidation: Maya's QtWebEngine can otherwise keep old viewer code
across library shutdown/relaunch. Deploy all extension scripts with the shared
page, including for non-Unreal hosts; they are loaded by the page and guard their
managed behavior according to the selected host.

## Regression checks and remaining acceptance

With python/ on PYTHONPATH:

```text
python -m unittest discover -s python/steamroller/tools/asset_library/tests -v
node tests/test_managed_queue.cjs
node tests/test_managed_ui.cjs
node tests/test_unreal_select_layout.cjs
```

The extension-delivery test checks the three route/cache policies, including a
/js/... URL with a query string. UI fixtures check shared-Variant behavior, exact
version/variant requests, remounts, target switching and queue state. These are
not a substitute for UE native browser/Details testing.

Before merge, test UE 5.7 and UE 5.8: open the library, confirm one catalog Variant
selector, select another variant with an overlapping version number, inspect
Preview versus Import controls, queue an import, cancel waiting work, switch
DCC targets, use Asset Tracker and close the editor. Also exercise main's GLB,
MaterialX and USDZ previews, login/sharing, Maya and standalone behavior. The
current evaluation environment cannot launch the studio's Windows Unreal editor.

## Queue logs and preparation progress

The queue exposes one shared Open Log button in a footer below a divider,
outside the scrolling job list. It invokes the editor-owned bounded log action
over /managed; no filesystem path comes from the page. Waiting-job cancellation
is on a separate action row below status and elapsed time. Install matching AssetVersioning sources, rebuild and restart so
unreal.AssetLibraryIntegration.open_import_log is available. Newly failed tracked
jobs expand the queue. Active rows show time since first observed by this page;
that timer is not a native job-start timestamp or proof of file progress.

The shared runner forwards hydration, measured copy and verification messages,
plus elapsed time in a slow preparation step. No new file progress is stated
explicitly instead of claiming a download is advancing. Dependencies still fail
strictly, with manifest membership differences recorded in the operation log.


The shared log footer follows the selected managed Unreal editor when multiple
bridges have contributed jobs. It does not open a different editor's log as an
arbitrary fallback. With only one known log origin and no managed target selected,
it can use that origin. This layout-only update needs the existing OpenImportLog
plugin API, but adds no native API and requires no C++ rebuild.
