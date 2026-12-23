"""Package an assembled asset USD into USDZ, two flavours:
  <name>_full.usdz   UsdUtils.CreateNewUsdzPackage: all layers kept (variants, payloads)
  <name>_flat.usdz   UsdUtils.CreateNewARKitUsdzPackage: flattened to one layer (current variant selection)
usage: python make_usdz.py <in.usd> <out_dir> <name>
"""
import os
import sys
import time
import zipfile
from pxr import Sdf, Usd, UsdUtils

src, out_dir, name = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(out_dir, exist_ok=True)


def prepared_root(src):
    """Copy of the root layer (scratchpad) without assetInfo['requires'] (folder-valued
    `asset` entries break the zip writer) and with every asset path made absolute."""
    layer = Sdf.Layer.FindOrOpen(src)
    tmp = Sdf.Layer.CreateAnonymous(".usda")
    tmp.TransferContent(layer)
    base = os.path.dirname(os.path.abspath(src))
    stripped = []
    def walk(spec):
        info = spec.GetInfo("assetInfo") if spec.HasInfo("assetInfo") else None
        if info and "requires" in info:
            info = dict(info); info.pop("requires"); spec.SetInfo("assetInfo", info)
            stripped.append(str(spec.path))
        for c in spec.nameChildren:
            walk(c)
    for p in tmp.rootPrims:
        walk(p)
    UsdUtils.ModifyAssetPaths(tmp, lambda a: os.path.normpath(os.path.join(base, a)).replace("\\", "/")
                              if a.startswith(".") else a)
    out = os.path.join(out_dir, f"_{name}_root.usda")
    tmp.Export(out)
    print("prepared root:", out, "stripped requires on", stripped)
    return out


src = prepared_root(src)


def web_root(src):
    """Flattened copy with <UDIM> pointed at tile 1001 (three.js has no UDIM support)."""
    flat = Usd.Stage.Open(src).Flatten()
    n = [0]
    def fix(a):
        if "<UDIM>" in a:
            n[0] += 1
            return a.replace("<UDIM>", "1001")
        return a
    UsdUtils.ModifyAssetPaths(flat, fix)
    out = os.path.join(out_dir, f"_{name}_web.usdc")
    flat.Export(out)
    print("web root:", out, "udim paths rewritten:", n[0])
    return out


web_src = web_root(src)

for flavour, fn, s in (("full", UsdUtils.CreateNewUsdzPackage, src),
                       ("flat", UsdUtils.CreateNewARKitUsdzPackage, src),
                       ("web", UsdUtils.CreateNewARKitUsdzPackage, web_src)):
    out = os.path.join(out_dir, f"{name}_{flavour}.usdz")
    if os.path.exists(out):
        os.remove(out)
    t = time.time()
    ok = fn(Sdf.AssetPath(s), out)
    dt = time.time() - t
    if not ok or not os.path.exists(out):
        print(f"[{flavour}] FAILED")
        continue
    size = os.path.getsize(out)
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
    exts = {}
    for n in names:
        e = os.path.splitext(n)[1].lower()
        exts[e] = exts.get(e, 0) + 1
    print(f"[{flavour}] {out}  {size/1e6:.2f} MB  {dt:.1f}s  files={len(names)} {exts}")
    for n in names[:40]:
        print("    ", n)
    st = Usd.Stage.Open(out)
    print("    opens:", bool(st), "defaultPrim:", st.GetDefaultPrim().GetPath() if st else None)
