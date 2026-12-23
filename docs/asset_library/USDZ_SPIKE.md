# USDZ as the 3D preview: spike results

**Question:** can the Asset Library show a version's 3D preview from a **USDZ**
packaged from the published USD, instead of (or next to) today's GLB? With
which viewer, in the browser and in the DCC panels?

**Answer: yes for three.js `USDLoader`, with a flattened "web" USDZ. Needle's
OpenUSD-WASM viewer is blocked by its license, not by its tech.**

- **three.js r186 `USDLoader`** (the same three.js we vendor for the MaterialX
  view) loads a flattened USDZ of `olivia`: 15 meshes, 187k triangles, 15
  textured materials, right scale.
  - **Browser:** 0.23 s load, 0.6 s to the first frame.
  - **Maya 2025 / 2026** (QtWebEngine 6.5.3, Chromium 108): works, WebGL2,
    0.7 s to the first frame.
  - **Maya 2024** (Chromium 87): fails (no import maps). Same limit as the
    MaterialX view: it keeps `<model-viewer>` + GLB.
- **Packaging is cheap:** `UsdUtils` packs olivia in **< 0.5 s**. No new
  dependency: `pxr` is already in the publish environment.
- **Needle USD Viewer** (OpenUSD 26.11 in WASM, full composition, MaterialX):
  **not tested with our assets.** It and its npm package `@needle-tools/usd`
  are licensed **PolyForm Noncommercial 1.0.0**. A studio needs a commercial
  license from Needle before using it, even to evaluate.

**Decision (2026-11-25): three.js `USDLoader` only.** Needle is dropped (no
commercial license sought). A USDZ preview, if built, goes through the vendored
three.js with the flattened `web` flavour.

Date: 2026-11-25. Everything ran locally: the published files on the pipeline
disk (`D:/Nextcloud/Pipeline`), a throwaway server, the in-app browser, and
Maya's QtWebEngine through `mayapy`. Nothing was written to the sandbox or to
the library.

## Test data

| Asset | Why | Materials |
|---|---|---|
| `olivia` default v001 | Real character: 15 meshes, `looks` / `representation` variants, payloads, 6-tile UDIM skin | UsdPreviewSurface, PNG textures |
| `rockA` default v004 | The MaterialX spike's asset | MaterialX (`open_pbr_surface`, EXR), see [finding 2](#findings-in-our-published-data) |

`primitive/cylinder` is not on this disk.

## USDZ flavours

`usdz_spike/make_usdz.py <usd> <out_dir> <name>` writes three packages:

| Flavour | How | olivia | rockA |
|---|---|---|---|
| `full` | `UsdUtils.CreateNewUsdzPackage`: every layer kept (variants, payloads, both representations) | 75.9 MB, 29 files | 0.05 MB, no materials |
| `flat` | `UsdUtils.CreateNewARKitUsdzPackage`: flattened to one `.usdc` at the authored variant selection | 66.3 MB, 11 files | 0.01 MB |
| `web` | `flat`, after `<UDIM>` paths are rewritten to tile `1001` | **30.5 MB**, 6 files | — |

For comparison, today's `olivia_default_v001.glb` is 31.8 MB.

## Results by viewer

| | three.js r186 `USDLoader` | Needle USD Viewer |
|---|---|---|
| `web` USDZ | ✅ correct ([browser](usdz_spike/img/three_olivia_web_browser.jpg), [Maya 2025](usdz_spike/img/three_olivia_web_maya2025.png)) | not tested (license) |
| `flat` USDZ | ⚠️ geometry fine, **no textures**: `Texture not found: …<UDIM>.png` | not tested |
| `full` USDZ (layers, variants, payloads) | ❌ `USDAParser` throws on our `.usd` text layers (`setting 'displayGroup'` of undefined) | it is built for this case (Hydra composition) |
| MaterialX | no: UsdPreviewSurface only | yes (MaterialX 1.39.5) |
| UDIM | no | not checked |
| Composition | references + variants at the authored selection; no external variant pick through `parse()` | full OpenUSD |
| Runtime | three.js already vendored (+4 files: `USDLoader.js`, `usd/USDAParser.js`, `USDCParser.js`, `USDComposer.js`) | ~58 MB npm package, needs `SharedArrayBuffer` → COOP / COEP headers |
| License | MIT | PolyForm Noncommercial |

**Today's GLB in the same three.js page** ([img](usdz_spike/img/three_olivia_glb_today.jpg))
looks darker and faceted next to the USDZ. The USDZ keeps the authored normals
and the UsdPreviewSurface values; the difference comes from our
`usd_gltf_export`, not from three.js. Not diagnosed further.

## Findings in our published data

1. **`assetInfo.requires` breaks USDZ packaging.** The assembled USD lists
   *folders* (`@./model/hero/v001@`, `@./looks/default/hero/textures/v001@`)
   as `asset` values. `UsdUtils` tries to zip them and throws
   `Failed to map '…/v001': No such file or directory`.
   - The spike packs a copy of the root layer without `requires` and with
     absolute paths (`make_usdz.py: prepared_root`).
   - **Fix:** the publish writes folder entries as `string`, or the USDZ step
     strips `requires` (it is pipeline metadata, not scene data).
2. **rockA's look points at a binding that does not exist.**
   `look_default_v002.usd` payloads `hero/materials/v001/binding.usd`; the disk
   has `hero/materials/binding_v001.usd`. So the assembled rockA has no
   material in any viewer (usdview included). Worth checking the look
   publish's path template.
3. **UDIM.** Olivia's skin has 6 tiles (1001–1006). Neither three.js nor glTF
   reads UDIM. The `web` flavour shows tile 1001 everywhere, so the other
   tiles' UV shells pick the wrong texture (visible on the torso and legs). The
   GLB export has the same limit. **Fix:** a UDIM → atlas bake at publish
   time, or accept it for previews.
4. **Texture weight.** Olivia's full-res PNGs make 66–76 MB packages. A
   preview flavour should reuse `texture_proxies.py` (1024 px) — the `web`
   package would drop well below the GLB.
5. **MaterialX looks** (rockA) need the same bake to UsdPreviewSurface as the
   baked-GLB mini-spike (`materialx_spike/bake_glb.py` maps the inputs). The
   MaterialX look-dev view stays as it is.

## ARKit / Quick Look

Not concluded. `UsdUtils.ComplianceChecker(arkit=True)` flags every shader as
"invalid shader node", but that is the checker environment: the pip `usd-core`
here registers no `UsdPreviewSurface` in `Sdr` (11 light nodes only). Check
with a full OpenUSD build's `usdchecker --arkit`, Reality Converter, or an
iPad.

## What it would take (if we go)

1. **Publish step** — **done (2026-11-25)**:
   `python/steamroller/tools/asset_library/usdz_preview.py` +
   `tests/test_usdz_preview.py`. It writes `<stem>_preview.usdz` next to the
   USD without modifying any published file (session layer + flattened copy),
   and registers it as `type='usdz'`. olivia: 6.0 MB in 1.9 s, loads in
   three.js in 0.12 s (browser) / 0.11 s (Maya 2025). Still open:
   MaterialX looks → baked UsdPreviewSurface, UDIM atlas.
2. **API** — **done (2026-11-25)**: `.usdz` → `model/vnd.usdz+zip` in
   `app/routes/media.py`; the catalog and the per-representation previews
   expose it as `viewer3d_usdz` (signed with the other media keys,
   `media_sign.MEDIA_KEYS`); the `usd_path` pick skips `.usdz` / `type='usdz'`
   so Reference / Import never get the preview. Tests in
   `test/test_library_catalog.py` and `test/test_media_auth.py`; SQL checked on
   a throwaway PG 18. Not deployed.
3. **UI** — **done (2026-11-25)**: `USDLoader` vendored (4 files),
   `web/js/usdz_view.js`, wired into Details (USDZ preferred, USDZ / GLB
   button, GLB fallback on failure; Maya 2024 keeps `<model-viewer>` + GLB).
   Checked in the in-app browser and Maya 2025 / 2024 QtWebEngine against the
   mock catalog with olivia's preview injected (the DEV API is not redeployed).
   Still open: a "Download USDZ" link / `ios-src` for AR once Quick Look is
   confirmed.
4. **Backfill** like `lv_assets/_generators/export_glbs.py`.

Open decision: keep the GLB for Maya 2024 and `<model-viewer>`, or drop it
once Maya 2024 is retired.

## Mini-spike: one USDZ with a `looks` variant set

**Question:** instead of one preview USDZ per look, can ONE USDZ keep the
`looks` variant set and the browser switch looks without downloading again?

**Answer: yes, with three.js r186, under three conditions.** Date: 2026-11-25.

| Asset | One USDZ (all looks) | Separate per-look USDZs | Look switch (browser / Maya 2025) |
|---|---|---|---|
| primitive cube v005, 4 looks | 1.82 MB | 1.87 MB (4 files) | 2–4 ms / 4–12 ms, colour checked per look ([img](usdz_spike/img/variants_cube_red.jpg)) |
| testScarabC v003, 2 looks | 0.89 MB | 1.79 MB (2 files) | ~10 ms, 7 meshes in both looks |

**How it is built** (`usdz_spike/build_variant_usdz.py`, the spike version;
superseded by `usdz_preview.generate(..., keep_looks=True)`, which also fixes
the LIVRPS issue below):
1. Per look, the usual preview flatten (`usdz_preview.generate(..., keep_temp=True)`).
2. A diff of those flattened layers under the default prim. What is equal in
   every look stays ONCE in a base layer; a prim present in every look with the
   same metadata stays **defined in the base**, and each look gets an `over`
   with just the properties that differ (cube: `inputs:file` of the texture;
   scarab: two `material:binding` targets). A prim missing in a look, or with
   other metadata, moves whole into the variants (scarab: `InnerTeeth_geo`, and
   `fangs_geoShape`, whose `MaterialBindingAPI` is only in one look: its mesh is
   duplicated per look).
3. The base is written as **USDC** and packed with `CreateNewUsdzPackage` (not
   the ARKit one, which flattens the variants away). Textures go to
   `tex/<look>/`.

**How it is read** (`usdz_spike/variants.html`): `USDLoader.parse` always
composes with no variant selection, so the page does what it does (unzip, parse
each layer, find the root) and calls
`new USDComposer().compose(root, assets, {looks: 'red'}, basePath)` itself. A
look switch re-composes from the already parsed package.

**The three conditions (three.js r186 limits):**
- **USDC root layer.** The USDA parser reads `variantSet "looks" = {…}` as a
  property: no variant is seen.
- **Defs in the base, overrides in the variants.** The composer indexes
  shaders per material from the base only: a shader DEFINED inside a variant
  is never applied (first build: no texture in any look). Attribute overrides
  (`_getAttributes`) and binding overrides (`_getMaterialBindingSpec`) from
  variants work. The differing properties must be REMOVED from the base: in
  USD a local opinion beats the variants (LIVRPS), so a value left in the base
  shows the authored look in usdview / Maya whatever the selection (three.js
  does not follow that order, which hid the bug in the browser).
  Still a three.js limit: shader CONNECTIONS are read from the base only, so a
  connection that differs between looks does not switch in the browser.
- **A private API.** `USDComposer` is internal to the loader; the page relies
  on its `compose(…, variantSelections, …)` signature, which may change with a
  three.js update.

**Trade-offs vs one USDZ per look:**
- Instant switch, one file per variant_version (one `usdz` resource instead of
  one per binding), smaller when looks share textures.
- All looks' textures are downloaded up front (heavy looks: everything at once).
- Only looks known when the package is built: a later look publish rebuilds
  the whole file (it is a new variant_version anyway).
- The per-binding previews of the Look selector would no longer be needed for
  looks, but representations (hero / proxy) would need the same treatment.

**Integrated (2026-11-25):**
- `usdz_preview.generate(usd, keep_looks=True)` / `--keep-looks`
  (`generate_with_looks`, `_merge_looks`): one `<stem>_preview.usdz` with every
  look; falls back to the flat preview when there are fewer than 2 looks.
  Tests: `tests/test_usdz_preview.py` (`KeepLooksTests`, checked in pxr per look).
- `web/js/usdz_view.js` parses the package once; `view.looks`, `view.look`,
  `view.setLook(name)`.
- Details: a look picker in the 3D viewbar, shown when the USDZ has 2+ looks;
  the pick is remembered per entry across its versions. Checked in the in-app
  browser (cube: 4 looks, switch 3 ms) and Maya 2025 (testScarabC: 2 looks,
  switch 12 ms).
- The variant-version previews of primitive cube / cylinder / sphere v005 and
  testScarabC v003 were rewritten in place with keep_looks (same paths, so the
  registered resources stay valid); make_testScarabC_files.py uses it.

## Every variant set: representation, LOD, looks (2026-11-25)

The assets' variant sets are not independent, so the package does not just
keep three sets side by side:
- primitive: geometry depends on `representation` only (hero 486 points, proxy
  54), but the texture depends on representation x look (`checker_red_2k` on
  hero, `checker_red_1k` on proxy);
- rockA: `LOD` exists only under some representations (`card`, `proxy` have
  none): 30 valid combinations out of 48;
- olivia: hero / proxy / standin (the standin has no mesh).

`usdz_preview.generate(usd, keep_variants=True)` / `--keep-variants`
(`generate_with_variants`, `_merge_variants`):
1. **Valid combinations** of representation -> LOD -> looks, each set read
   after the previous selections (a set not offered there is `None`, `na` in
   names). Every set the asset has is kept, even with one value (shown as a
   one-option picker, as the model has it).
2. **Each combination flattened** as for one preview; a texture is converted
   once whatever combinations use it (one `tex/` folder).
3. **Only the asset's own variant sets, nested like the published USDs.**
   Each difference goes to the smallest set of sets it depends on: identical
   everywhere -> the base; one set -> that set's variants (a representation's
   geometry once, not once per look); several -> nested variants in nesting
   order, `/root{representation=proxy}{looks=red}` (the published look layers
   nest representation inside each look). A set some combinations lack (LOD)
   nests under the set that decides it: `/root{representation=hero}{LOD=lod1}`.
   Same base / override rules as for looks (defs in the base, differing
   properties only in variants). No extra variant set (an earlier
   `preview_combo` set was dropped) and no metadata: where each set is
   declared tells which combinations exist (representation / looks on the
   default prim, LOD only inside the representations that have it). three's
   USDC parser does not read dictionaries, so assetInfo could not carry it.
4. **The viewer resolves the variants itself** (`usdz_view.js`
   `applyVariants`): the specs of the picked variants, nested ones included,
   are merged into their plain paths and three composes a layer without
   variants (its composer only applies one level and indexes shaders outside
   variants only). It enumerates the valid combinations from the declared
   sets, as pxr does.

| Asset | Sets kept | Combinations | Placement | Package |
|---|---|---|---|---|
| primitive cube v005 | representation 2, looks 4 | 8 | geometry -> representation; texture -> representation+looks (nested) | 2.42 MB |
| testScarabC v003 | looks 2 | 2 | bindings -> looks | 0.89 MB |
| rockA v004 | representation 4, LOD 4, looks 3 | 30 | representation; representation+LOD (nested) | 0.02 MB |
| olivia v001 | representation 3 | 3 | all -> representation | 9.89 MB (GLB, hero only: 31.8 MB) |

**Checked:**
- Tests (`KeepVariantSetsTests`): in pxr, every combination of the package
  resolves like the source (texture, geometry, LOD attribute); geometry lands
  in `representation`, the look x representation texture nested in
  `representation`+`looks`; the package has only representation / LOD / looks
  (LOD only inside hero); each texture packed once.
- Browser, `applyVariants` + compose vs pxr on the packages: same texture file
  and mesh count per combination (cube red/blue x 2k/1k; rockA 30 valid
  combinations, card / proxy without LOD; olivia 15 / 15 / 0). Maya 2025:
  rockA pickers, card disables LOD, 2 meshes, no error.
- three.js (in-app browser, WebGPU) against pxr on the package: same mesh
  count per combination (rockA auto/lod2 1, auto/all 3, card 2, proxy 1;
  olivia hero 15, proxy 15, standin 0), a different texture per cube
  combination; switches in 1–18 ms.
- Maya 2025 (WebGL2): rockA's three pickers, `card` disables LOD, 2 meshes.

**UI:** one picker per set in the 3D viewbar (`rep:`, `LOD:`, `look:`); a
value marked `*` is not valid with the other picks and moves them to the
closest combination; a set the combination lacks shows `—`; a set comes back
to its last value (card -> hero restores the LOD).

## One preview per version (2026-11-25)

With the variant sets kept, the version's preview USDZ is the only preview a
publish needs to write and register:
- the 3D view and its rep / LOD / look pickers read it;
- the MaterialX view takes its geometry from it at the picked combination
  (`mtlx_view.mount({usdz, selection})`), the `.mtlx` files from the texture
  sets (API `/previews`): checked on DEV, testScarabC default 7/7 meshes by
  binding, yellow 6/7 (fangs is unbound in yellow, as in the source);
  primitiveUSDZ hero / proxy x looks;
- in USDZ mode the Representation / Look bar keeps only the MaterialX button.

The examples (primitiveUSDZ, testScarabC) now write and register only the
version's `_preview.usdz` (published end to end on a throwaway DB: 15 + 3
previews, none per representation / binding). The per-representation /
per-binding previews written earlier are still on disk and registered in DEV;
nothing reads them in USDZ mode.

## How to rerun

```
# Python with pxr (here: C:\Libraries\python\Python312)
python usdz_spike/inspect_usd.py <assembled.usd>
python usdz_spike/make_usdz.py <assembled.usd> <spike_folder>/out olivia
python usdz_spike/serve.py 8791     # serves its own folder: copy it next to out/
# browser: http://127.0.0.1:8791/three_usd.html?file=out/olivia_web.usdz  (or a .glb)
"C:/Program Files/Autodesk/Maya2025/bin/mayapy.exe" materialx_spike/qtwebengine_check.py \
    "http://127.0.0.1:8791/three_usd.html?file=out/olivia_web.usdz" maya2025.json maya2025.png 60
```

`three_usd.html` loads three.js 0.186.0 from jsDelivr and sets
`window.SPIKE` in the shape `qtwebengine_check.py` reads.
