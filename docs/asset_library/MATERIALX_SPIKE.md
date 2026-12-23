# MaterialX viewer: spike results (task 1)

**Question:** can the Asset Library's 3D viewer show a look's **published
MaterialX** on its GLB geometry, in the browser and in the DCC panels, at an
acceptable cost? And with which library?

**Answer: go, with option A (three.js `MaterialXLoader`) and three conditions.**
1. A server step serves a cleaned `.mtlx`.
2. Publishes make browser-sized texture proxies.
3. The GLB export adds normals and tangents.

Without those three, neither option shows our real looks.

**In Maya:** option A works as is in **Maya 2025 and 2026** (QtWebEngine
6.5.3, Chromium 108, WebGL2 backend, 0.77 s). It does **not** run in **Maya
2024** (Chromium 87) without a bundled build. See
[Maya / QtWebEngine](#maya--qtwebengine).

**Decision (2026-11-23): Maya 2024 is out of scope.** No bundled /
transpiled build is made. In Maya 2024 the MaterialX button is simply hidden
and the Details view keeps `<model-viewer>`.

**Mini-spike, baked GLB:** a look turned at publish time into one
self-contained GLB (geometry + glTF PBR material + embedded textures) works in
the **current** viewer (`<model-viewer>`), in every Maya including 2024, in
about 0.3–0.4 s. It is the right **default preview**; MaterialX stays the
look-dev view. See [Mini-spike: baked GLB](#mini-spike-baked-glb).

Date: 2026-11-23. Everything ran locally: the published files on the pipeline
disk, a throwaway server, the in-app browser, and Maya's QtWebEngine through
`mayapy`. Nothing was written to the sandbox or to the library.

## What was tested

| | Option | How |
|---|---|---|
| **A** | three.js `MaterialXLoader` (`three@0.186.1`, `WebGPURenderer` with WebGL2 fallback, TSL node materials) | `materialx_spike/three_loader.html` |
| **B** | Official MaterialX Web Viewer (MaterialX JS / WASM shader generation + three.js r183 `WebGLRenderer`) | A local copy of academysoftwarefoundation.github.io/MaterialX, served by `serve.py` |
| — | Baseline: today's `<model-viewer>` on the GLB's glTF material | not re-tested (known) |

Test data:
- **`primitive/cylinder`**: our `material1.mtlx` (MaterialX 1.39, `open_pbr_surface` + a PNG checker, written by the pipeline team).
- **`rockA` hero, body**: a real look exported by Maya LookdevX: `open_pbr_surface`, five 4K EXR maps (diffuse ACEScg, ARM, normal, height, spec), `<UDIM>` paths, normal map, displacement, an Autodesk converter node.

## Results

| | A: three.js loader | B: official viewer |
|---|---|---|
| `primitive/cylinder` | ✅ correct ([img](materialx_spike/img/a_primitive_cylinder.jpg)) | ⚠️ material generated, but **nothing drawn on our GLB** (see below) |
| `rockA`, `.mtlx` as published | ❌ silently white ([img](materialx_spike/img/a_rockA_raw_mtlx.jpg)) | ❌ WASM exception in shader generation |
| `rockA`, cleaned `.mtlx` + PNG proxies | ✅ correct ([img](materialx_spike/img/a_rockA_sanitized_proxies.jpg)) | ✅ on its own shaderball ([img](materialx_spike/img/b_official_rockA_on_shaderball.jpg)); ❌ nothing drawn on our GLB |
| `open_pbr_surface` | yes (since three r18x; r170/r180 only `standard_surface`) | yes |
| Unsupported in our looks | `displacement`, `geometry_coat_tangent` (warned), `adsk_converter` | `adsk_converter` |
| Library download | 625 KB compressed / 4.2 MB raw (20 files) | 1.3 MB compressed / 6.7 MB raw (`main.js`, `.wasm`, `.data`), plus a 5.9 MB HDR environment |
| Load to first frame, rockA with proxies | **0.83 s** (WebGPU; CDN included) | shader generation 50 ms; whole load not measured |
| Load, rockA with raw EXR | 9.3 s, **68 MB** of textures | cannot read EXR |
| JavaScript features | needs Chrome ≥ 94 (`static {}`), ≥ 92 (`.at`); `.toReversed` (110) only in a fallback path | needs Chrome ≥ 92 (`.at`, once) |
| Integration | three.js modules: plain code we own, same API as the rest of the page | a full app (webpack bundle): its UI, its camera, its loaders |

Timings were taken in the in-app browser. Its pane was hidden part of the time,
and a hidden pane throttles rendering: one WebGL2 run "took" 22 s until the
pane was shown. Treat the timings as orders of magnitude. The Maya runs below
used a visible window.

## Maya / QtWebEngine

`materialx_spike/qtwebengine_check.py` opens the page in a plain
`QWebEngineView`, which is what the `stage_maya` panel uses, through each
Maya's `mayapy`. The test page was option A on rockA, cleaned `.mtlx` + PNG
proxies.

| Maya | Qt / Chromium | WebGL2 | WebGPU | Import maps | Result |
|---|---|---|---|---|---|
| 2025 | PySide6 6.5.3 / Chrome 108 | yes | no | yes | ✅ WebGL2 backend, first frame **0.77 s**, no errors ([img](materialx_spike/img/a_rockA_maya2025_qtwebengine.png)) |
| 2026 | PySide6 6.5.3 / Chrome 108 | yes | no | yes | ✅ same, 0.77 s |
| 2024 | PySide2 5.15.2 (QtWebEngine 5.15.7) / Chrome 87 | yes | no | **no** | ❌ `SyntaxError: Unexpected reserved word`: top-level `await` in a module needs Chrome 89, and import maps are missing too |

What this means:
- three.js falls back to WebGL2 on its own ("WebGPU is not available, running
  under WebGL2 backend"). No configuration is needed.
- Maya 2024 needs the viewer as **one bundled, transpiled script**
  (e.g. esbuild, target `chrome87`, no top-level await, an `.at()` polyfill),
  or it keeps `<model-viewer>`.

## What breaks today, whatever the option

These are problems in **our published data**. Each one is a task of the epic.

1. **The `.mtlx` files from LookdevX are not well-formed XML.** `<UDIM>` is
   written raw inside attributes (`value="…body_diffuse.<UDIM>.exr"`).
   - Browser XML parsers reject it, so three.js silently fell back to an empty
     material.
   - The MaterialX C++ parser (option B) accepts it.
   - Our own `material1.mtlx` escapes it (`&lt;UDIM&gt;`).
   - **Fix:** escape it when serving.
2. **Autodesk-only nodes.** `adsk_converter` (color3 → float, feeding
   `specular_weight`) is not in the MaterialX standard library.
   - Option B throws in shader generation; option A reports it as unsupported.
   - **Fix:** drop it or replace it when serving (the spike drops the input,
     so the shader default is used), and ask look-dev to avoid it.
3. **`displacement`** is not supported by the three.js loader (it is ignored).
   - Not a problem for a preview. **Fix:** drop it when serving.
4. **4K EXR textures:** ~24 MB each, about 70 MB for a rock.
   - Browsers cannot decode EXR. Option B loads textures as `<img>`; option A
     needs three's `EXRLoader` plus a conversion step.
   - In-browser decoding works (the spike does it), but takes ~3 s per map on
     the main thread.
   - **Fix:** make PNG/JPG proxies at publish time.
     - `oiiotool` (shipped with Arnold) does it in < 1 s per map: 1024 px PNGs
       of 0.3–2.3 MB, **12–15× smaller**.
     - Color maps go to sRGB; data maps stay linear.
     - The spike treats ACEScg as linear sRGB, which is an approximation; a
       proper ACEScg → sRGB transform needs the OCIO config.
5. **`<UDIM>`:** only tile 1001 exists in the tested looks. The spike's server
   answers the first tile. A real multi-tile UDIM look would need an atlas.
6. **Our GLBs have no tangents, and rockA's has no normals.**
   - Normal maps need both; both viewers compute them at load time.
   - **Fix:** have `usd_gltf_export` write normals always and tangents (or
     compute them on load, as option A does).
7. **Relative texture paths.** The `.mtlx` points at `../../../textures/…`.
   - Served through the API by id, those paths resolve nowhere.
   - **Fix:** rewrite them to absolute, signed URLs when serving.
   - Option B also prefixes the `.mtlx` folder to **every** path, even
     absolute ones; the spike server had to answer those.
8. **Which material goes on which mesh** is not in the `.mtlx` (no `<look>` /
   `materialassign`). It is in the binding USD.
   - Example: rockA hero binds `Body` to `rock_geo`, while `cape` and `hair`
     are separate `.mtlx` files.
   - The GLB keeps only prim names, without the hierarchy.
   - The spike put the single material on every mesh.
   - **Fix:** the API returns the mesh → `.mtlx` / material mapping from the
     binding (task 4).

## Why option A

- **It works end to end on a real look** once the data is cleaned. Option B
  could not draw on our GLBs, for a reason the spike did not find: its own
  geometry renders our material fine, and bounds and assignment are normal.
  Debugging it means working inside a third-party app bundle.
- **It is a library, not an app.** It goes into the existing Details panel next
  to (or in place of) `<model-viewer>`, with our camera and our shading modes
  (Shaded / Light / Flat / Wireframe are a few lines on node materials).
  Option B brings its own UI, camera rules and assumptions (e.g. a fixed
  near plane, the path prefixing).
- **It is smaller**, and three.js is already in the page indirectly
  (`<model-viewer>` bundles it).
- **The node coverage was enough for our looks** once the Autodesk node and
  displacement were removed. Option B's MaterialX generator is the reference
  (fidelity), but the coverage gap did not show on these looks.

**What option A costs:**
- **Compatibility.** three r186 needs Chrome ≥ 94.
  - Maya 2025/2026 ship QtWebEngine 6.5.3 (Chromium 108): **checked, works**
    with the WebGL2 backend (no WebGPU before Chrome 113). `.toReversed` (Chrome
    110) is only in a fallback path that our looks do not reach; a one-line
    polyfill covers it anyway.
  - **Maya 2024 ships QtWebEngine 5.15.7 (Chromium 87): checked, fails**
    (top-level `await`, no import maps). It needs a bundled build (esbuild,
    target `chrome87`) with an `.at()` polyfill. Otherwise Maya 2024 keeps
    `<model-viewer>`.
- **Upkeep.** The loader is an `examples/jsm` module whose API changed between
  r170, r180 and r186, so pin and vendor the version.

## Changes to the epic's tasks

| Task | Change |
|---|---|
| 2: API serves `.mtlx` + textures | **Done in the API (2026-11-23, not deployed):** `GET /asset-database/media/<id>` serves a `.mtlx` resource cleaned, as listed here. Details: <UDIM> escaped; `adsk_*` and `displacement` dropped; texture paths become `<id>/files/<token>/<name>?exp=&sig=`, relative to the `.mtlx` URL, which both viewers resolve; first UDIM tile; a `.png`/`.jpg` proxy next to an `.exr` is used and color maps become `srgb_texture`. `GET /asset-database/media/<id>/files/<token>/<name>` streams the textures. Code: `api_database/app/mtlx_media.py`, `routes/media.py`; tests: `test/test_mtlx_media.py`. Checked against a local API with `MEDIA_AUTH=enforce`: `three_loader.html` read rockA's `.mtlx` from the API (signed, other origin) and rendered it in 0.42 s, with no in-page fixes. Proxy convention for task 5: **same path and name as the EXR, `.png` / `.jpg` extension** |
| 3: catalog exposes the `.mtlx` | **Done in the API (2026-11-23, not deployed).** `GET /asset-database/library/variant-versions/<id>/previews` now gives each `looks[]` row (look variant × representation) a `materials` list. Each entry is one `.mtlx` of a texture set its binding pins: `{texture_set_name, texture_set_version, texture_set_version_id, resource_id, mtlx}`, where `mtlx` is a signed `/asset-database/media/<id>` URL. All the bindings of the version are read in one query; the `.usd` material files are skipped. Code: `core_database/repositories/library/library_catalog_repo.py` (`_PREVIEW_MATERIALS_SQL`), `app/media_sign.py` (`sign_previews`); tests in `test/test_library_catalog.py`. Checked on a local database: cube `default` hero/proxy each list `primitive_texture_set` v1, and the signed URL serves the cleaned `.mtlx`. **Deploy note:** `core_database/` is baked into the API image (only `app/` is hot-mounted), so this needs an image rebuild |
| 4: material assignment | **Done in the API (2026-11-23, not deployed).** Each `looks[]` row of the previews now has `assignments: [{prim, material, resource_id, mtlx}]`.<br>• How it is read: `app/binding_map.py` reads the look representation's binding USD with `pxr.Sdf` (the layer only, no composition, cached by path + mtime). It returns each `material:binding` prim with its material file and material name: a referenced `.mtlx` gives `</MaterialX>/Materials/<name>`; a referenced `.usd` gives its `.mtlx` sibling with the same name. That is then joined with the look's `.mtlx` resources.<br>• Viewer side: a mesh takes an assignment when its GLB node's `extras.usdPath` is the prim or below it (`/root/hero/geo/rock_geo/rock_geoShape_LOD0` under `/root/hero/geo/rock_geo`).<br>• When it is `null`: no binding file, unreadable, or no `pxr`. The viewer then puts one material on everything.<br>• Changes: `usd-core` added to `api_database/app/requirements.txt` (image rebuild). The repo query also returns `binding_resource_id`. Tests: `test/test_binding_map.py`.<br>• Checked: cube hero / proxy on a local database (`/root/<rep>/geo/cube_geo` → `material1_mtl`, signed), and the real rockA hero binding (`/root/hero/geo/rock_geo` → `default_mat` from `body/v001/material.mtlx`).<br>• Collection bindings (`material:binding:collection:*`) are read too (2026-11-23): one entry per prim the collection's `includes` list, following included collections, when the collection is authored in the binding layer. Not applied, as approximations: `excludes`, the expansion rule and binding strength (the viewer's longest bound prim path wins). |
| 5: browser textures | **Done as a tool (2026-11-23), not yet called by the publish.** `asset_library` `texture_proxies.py` (function + CLI) writes a PNG next to every non-browser texture of a `.mtlx` (all UDIM tiles, 1024 px), in the convention task 2 reads.<br>• Color vs data comes from the `.mtlx`: color3 / color4 not `none` / `raw` is color.<br>• Color maps go to sRGB. ACEScg gets the AP1 → Rec.709 matrix: Arnold's `oiiotool` is built **without OCIO**, so the matrix is built in. `oiiotool --ccmatrix` takes it **transposed** (row vector); `tests/test_texture_proxies.py` checks a real EXR pixel against the math.<br>• Re-runs skip proxies that are up to date.<br>• Checked on rockA hero body (91 MB of EXR → 6.4 MB of PNG, ~3 s) and through the API into `three_loader.html` ([img](materialx_spike/img/a_rockA_api_texture_proxies.jpg); warmer than the spike shots, which treated ACEScg as linear sRGB).<br>• **Still to do:** call `make_for_mtlx()` from the look publisher (not in these repos), and run the CLI over the existing library (it writes to storage: by hand) |
| new: exporter | **Done (2026-11-23, `usd_gltf_export` is not under git):**<br>• A mesh with no authored normals gets smooth, area-weighted normals, accumulated per USD point so UV seams do not show.<br>• Every node carries `extras.usdPath` (the mesh's prim path).<br>• Checked on rockA hero (no normals before: now `NORMAL`, `usdPath /root/hero/geo/rock_geo/rock_geoShape_LOD0`) and on the primitive cube.<br>• Tangents are still computed by the viewer (three.js `computeTangents`).<br>• **Existing GLBs** keep the old shape until republished or regenerated. rockA's current GLB was even written by Blender's exporter |
| 6: UI | **Done (2026-11-23, not deployed).** A **MaterialX** button in the Details Representation / Look bar.<br>• **What it does:** it mounts `web/js/mtlx_view.js` (loaded on demand) over `<model-viewer>`, with the representation's model GLB, the look's `.mtlx` (task 3) and `assignments` (task 4). Normals and tangents are computed when missing; an EXR with no proxy is decoded in the page; WebGPU or WebGL2.<br>• **three.js:** r186 is vendored unbundled in `web/vendor/three/` (21 files, 4.2 MB, the import closure of the loaders used) and mapped by an import map in the page's `<head>`. `bridge_core` now also serves `/js/`.<br>• **Where it shows:** hidden without import maps (Maya 2024 keeps `<model-viewer>`; the full page was checked there: no errors). All four shading modes work (task 7).<br>• **Checked:** on a local API + page, cube hero / proxy, switching representation, wireframe, off. The new-exporter GLB placed the material by binding ("1/1 meshes by binding", [img](materialx_spike/img/d_asset_library_materialx_mode.jpg)). In Maya 2025 / 2026 QtWebEngine with the vendored three (`materialx_spike/mtlx_view_check.html`): WebGL2, 0.77 s, assigned by binding |
| 7: shading modes | **Done (2026-11-23, not deployed).** `mtlx_view.js` `setMode()` has the four `<model-viewer>` modes on node materials: **Shaded** (the MaterialX material), **Light** (grey clay `MeshStandardNodeMaterial` that keeps the look's `normalNode`), **Flat** (`MeshBasicNodeMaterial` with the look's `colorNode`, unlit), **Wireframe** (the material as wires). Variants are made once per material and disposed with the view; the viewbar no longer disables Light / Flat. |
| look-dev | Ask LookdevX users to avoid Autodesk-only nodes in published looks, or provide the mapping to standard nodes |

## Mini-spike: baked GLB

**Question:** instead of reading MaterialX in the viewer, can a publish write
one GLB with the geometry and the look's textures inside (a "snapshot"), and
how does it compare?

**How:** `materialx_spike/bake_glb.py <geometry.glb> <material.mtlx> <out.glb> [size]`.
1. It reads the `.mtlx` and follows the surface shader's inputs (`open_pbr_surface`,
   `standard_surface`, `UsdPreviewSurface`, `gltf_pbr`) to their images.
2. It builds glTF textures with `oiiotool`:
   - base color (× the ARM's AO channel, as rockA's graph does), converted to
     sRGB;
   - metallic / roughness packed G / B;
   - the normal map.
3. It computes normals when the mesh has none.
4. It writes a GLB with everything embedded.

This is a **texture-based conversion**, not a render bake. A graph with
procedural nodes (noise, ramps, texture mixes) is reported in
`needs_render_bake`; those looks would need a real bake (Blender / Cycles,
installed: 4.5 and 5.0, or MaterialX's texture baker). Neither test look
needed one.

| | Today's preview GLB | Baked GLB (1024 px) | MaterialX in three.js |
|---|---|---|---|
| `primitive/cylinder` | ✅ ([img](materialx_spike/img/c_cylinder_today_glb.jpg)), base color only, which is all this look has | ✅ same ([img](materialx_spike/img/c_cylinder_baked_glb.jpg)); 0.8 MB, baked in 0.25 s | ✅ |
| `rockA` hero | ❌ white, faceted: no texture, no normals ([img](materialx_spike/img/c_rockA_today_glb.jpg)) | ✅ color, AO, roughness, normal map ([img](materialx_spike/img/c_rockA_baked_glb_maya2024.png)); **3.7 MB, one file**, baked in 3.4 s from the 4K EXRs | ✅ (cleaned `.mtlx` + proxies) |
| Viewer | `<model-viewer>` (today) | `<model-viewer>` (today), no change | three.js r186 (new) |
| Maya 2024 (Chromium 87) | ✅ | ✅ **387 ms** | ❌ needs a bundled build |
| Maya 2025 (Chromium 108) | ✅ | ✅ 295 ms (cylinder 274 ms) | ✅ 770 ms |
| API / server work | — | none: a GLB resource, served as today | tasks 2–3 (done), mapping, proxies |
| Fidelity | poor | glTF PBR approximation: no coat / sheen / SSS unless KHR extensions, procedurals frozen | the shader itself |
| Changing the look | — | re-bake (seconds per look) | instant |

**Conclusion: do both, for different jobs.**
- **Baked GLB = the default preview.** It goes on the card, in the Details 3D
  view, in Maya 2024, and in any tool that reads glTF. It replaces the GLB the
  publish writes today, so the viewer and the API stay as they are. It fixes
  today's flat, white previews.
- **MaterialX = the look-dev view.** It is an optional mode for supervisors and
  look-dev, when the real shader matters (tasks 4–7).

What a production baker needs beyond the spike:
- **Multi-material assets:** one glTF material per bound material, from the
  binding. This is the same mapping as task 4.
- **Color:** an OCIO ACEScg → sRGB transform.
- **Extensions:** KHR extensions for coat, sheen and transmission when a look
  uses them.
- **Procedural looks:** a render-bake fallback for `needs_render_bake`.
- **Where it runs:** in the publish (or a farm job right after), registering
  the GLB as today's `glb` resource.

## Not done / open

- **Inside a running Maya session.** The check used `mayapy` with the same
  QtWebEngine and a plain `QWebEngineView`. It was not run inside the docked
  `stage_maya` panel of an interactive Maya, nor next to Viewport 2.0 sharing
  the GPU.
- **A bundled build for Maya 2024**: not done, by decision (2026-11-23: Maya
  2024 is out of scope; it keeps `<model-viewer>`).
- **Multi-material assets** (rockA cape/hair, olivia) were not tested; this
  depends on task 4's mapping.
- **Option B on our GLBs:** why nothing is drawn was not diagnosed.
- **Color management:** ACEScg maps were converted as if linear sRGB. Compare
  against Maya / Arnold renders before calling the look "right".
- **Timings on a cold cache.** three.js came from the CDN in every run; a
  vendored copy will differ.

## Running the spike again

```bash
cd asset_library/9.9.99_dev/docs/materialx_spike
# proxies (optional): EXR -> PNG next to nothing in the library, in a temp folder
python make_proxies.py D:/Nextcloud/pipeline/assets/rockA/default/looks/default/hero/textures <tmp>/proxies/pipeline/assets/rockA/default/looks/default/hero/textures
# server (MXVIEWER_DIR only for option B: a local copy of the official viewer build)
PROXY_DIR=<tmp>/proxies MXVIEWER_DIR=<tmp>/mxviewer python serve.py 8790
```

Then open:

- Option A:
  ```
  http://127.0.0.1:8790/three_loader.html?geom=/pipeline/assets/rockA/default/model/hero/v001/rockA_default_model_hero_v001.glb&file=/sanitized/pipeline/assets/rockA/default/looks/default/hero/materials/body/v001/material.mtlx%3Fproxy%3D1
  ```
  - `&webgl` forces WebGL2;
  - `file=` without `/sanitized/` loads the `.mtlx` as published;
  - `&sanitize=1` cleans it in the page instead.
  - `window.SPIKE` holds the measurements.
- Option B: `http://127.0.0.1:8790/mxviewer/index.html?geom=…&file=…`, with the
  same values.

In Maya's QtWebEngine (the server must be running), with `<url>` being one of
the URLs above:

```bash
"C:/Program Files/Autodesk/Maya2025/bin/mayapy.exe" qtwebengine_check.py "<url>" out.json shot.png 60
```

`out.json` holds the Qt / Chromium versions, WebGL2 / WebGPU / import map
support, `window.SPIKE` and the console. `shot.png` is a capture of the window.

`serve.py` is read-only and localhost-only. `/sanitized/<path>.mtlx[?proxy=1]`
returns the `.mtlx` as task 2 would serve it, and the cleaning steps it applied
go in the `X-Spike-Fixes` header.
