"""Spike: ONE preview USDZ that keeps a `looks` variant set.

    python build_variant_usdz.py <published usd> <out.usdz> [--variant-set looks]

1. Per look: usdz_preview.generate(..., variants={looks: L}, keep_temp=True) gives a
   flattened single layer (proxy hidden, textures -> PNG in its temp folder).
2. Texture paths of each look are rewritten to <look>/<png> in one shared folder.
3. The layers are diffed prim by prim under the default prim:
     - a subtree identical in every look stays ONCE in the base layer
     - a prim whose own fields are identical but some children differ stays in the
       base, and the diff goes on into its children
     - a prim whose own fields differ moves, with its subtree, into each variant
       /root{looks=L}<relative path>
4. The base layer (variantSet looks, selection = the authored look) is packed with
   UsdUtils.CreateNewUsdzPackage (NOT the ARKit one, which would flatten the
   variants away).
"""
import os
import shutil
import sys
import tempfile
import time
import zipfile

sys.path[:0] = [r"D:\steamroller_pipeline\packages\steamroller\asset_library\9.9.99_dev\python",
                r"D:\steamroller_pipeline\packages\steamroller\client_database\9.9.99_dev\python"]
from pxr import Sdf, Usd, UsdUtils  # noqa: E402
from steamroller.tools.asset_library import usdz_preview  # noqa: E402

src, out = sys.argv[1], sys.argv[2]
VSET = sys.argv[sys.argv.index("--variant-set") + 1] if "--variant-set" in sys.argv else "looks"
t0 = time.time()

stage = Usd.Stage.Open(src)
root_prim = stage.GetDefaultPrim()
looks = list(root_prim.GetVariantSet(VSET).GetVariantNames())
authored = root_prim.GetVariantSet(VSET).GetVariantSelection()
del stage
print("looks:", looks, "authored:", authored)

work = tempfile.mkdtemp(prefix="usdz_variants_")
tex_dir = os.path.join(work, "tex")
layers, temps, sizes = {}, [], {}
for look in looks:
    rep = usdz_preview.generate(src, out_dir=work, variants={VSET: look}, keep_temp=True)
    temps.append(rep["temp"])
    sizes[look] = rep["bytes"]
    flat = Sdf.Layer.FindOrOpen(os.path.join(rep["temp"], os.path.splitext(os.path.basename(rep["usdz"]))[0] + ".usdc"))
    layer = Sdf.Layer.CreateAnonymous(look + ".usda")
    layer.TransferContent(flat)
    os.makedirs(os.path.join(tex_dir, look), exist_ok=True)

    def move_tex(p, look=look):
        if p and os.path.isfile(p) and os.path.dirname(os.path.abspath(p)).endswith(os.sep + "tex"):
            dst = os.path.join(tex_dir, look, os.path.basename(p))
            shutil.copyfile(p, dst)
            return "./tex/%s/%s" % (look, os.path.basename(p))
        return p
    UsdUtils.ModifyAssetPaths(layer, move_tex)
    layers[look] = layer

base = Sdf.Layer.CreateAnonymous("base.usda")
base.TransferContent(layers[authored])
root_path = Sdf.Path("/" + root_prim.GetName()) if False else base.rootPrims[0].path


def subtree_text(layer, path):
    tmp = Sdf.Layer.CreateAnonymous("x.usda")
    Sdf.CreatePrimInLayer(tmp, "/X")
    Sdf.CopySpec(layer, path, tmp, "/X")
    return tmp.ExportToString()


def own_text(layer, path):
    """The prim's own fields + properties, without its children."""
    tmp = Sdf.Layer.CreateAnonymous("x.usda")
    Sdf.CreatePrimInLayer(tmp, "/X")
    Sdf.CopySpec(layer, path, tmp, "/X")
    spec = tmp.GetPrimAtPath("/X")
    for c in list(spec.nameChildren):
        del spec.nameChildren[c.name]
    return tmp.ExportToString()


def meta_text(layer, path):
    """The prim's own metadata only (type, apiSchemas...), no properties, no children."""
    tmp = Sdf.Layer.CreateAnonymous("x.usda")
    Sdf.CreatePrimInLayer(tmp, "/X")
    Sdf.CopySpec(layer, path, tmp, "/X")
    spec = tmp.GetPrimAtPath("/X")
    for c in list(spec.nameChildren):
        del spec.nameChildren[c.name]
    for p in list(spec.properties):
        spec.RemoveProperty(p)
    return tmp.ExportToString()


def prop_text(layer, prop_path):
    spec = layer.GetPropertyAtPath(prop_path)
    if spec is None:
        return None
    tmp = Sdf.Layer.CreateAnonymous("x.usda")
    Sdf.CreatePrimInLayer(tmp, "/X")
    Sdf.CopySpec(layer, prop_path, tmp, Sdf.Path("/X").AppendProperty(prop_path.name))
    return tmp.ExportToString()


def vpath_of(look, path):
    rel = str(path)[len(str(root_path)) + 1:]
    return Sdf.Path(str(root_path) + "{%s=%s}" % (VSET, look) + rel)


moved, overridden = [], []


def place(path):
    texts = {l: (subtree_text(layers[l], path) if layers[l].GetPrimAtPath(path) else None) for l in looks}
    if len(set(texts.values())) == 1:
        return                                           # identical everywhere: stays in base
    present = all(layers[l].GetPrimAtPath(path) for l in looks)
    if present and len({meta_text(layers[l], path) for l in looks}) == 1:
        # same prim in every look: it stays DEFINED in the base (three.js indexes
        # shaders / materials from the base only); each look gets an `over`
        # with just the properties that differ, then the children are diffed.
        props = set()
        for l in looks:
            props |= {p.name for p in layers[l].GetPrimAtPath(path).properties}
        for name in sorted(props):
            pp = path.AppendProperty(name)
            if len({prop_text(layers[l], pp) for l in looks}) == 1:
                continue
            for l in looks:
                if layers[l].GetPropertyAtPath(pp) is None:
                    continue
                vp = vpath_of(l, path)
                Sdf.CreatePrimInLayer(base, vp)
                Sdf.CopySpec(layers[l], pp, base, vp.AppendProperty(name))
            overridden.append(str(pp))
        children = set()
        for l in looks:
            children |= {c.name for c in layers[l].GetPrimAtPath(path).nameChildren}
        for name in sorted(children):
            place(path.AppendChild(name))
        return
    # the prim itself differs (missing in a look, other type / schemas):
    # the whole subtree goes to the variants (three.js may not see it)
    if base.GetPrimAtPath(path):
        parent = base.GetPrimAtPath(path.GetParentPath())
        del parent.nameChildren[path.name]
    for l in looks:
        if not layers[l].GetPrimAtPath(path):
            continue
        vpath = Sdf.Path(str(root_path) + "{%s=%s}" % (VSET, l) + str(path)[len(str(root_path)) + 1:])
        Sdf.CreatePrimInLayer(base, vpath.GetParentPath()) if vpath.GetParentPath() != vpath.GetPrimPath().GetParentPath() else None
        Sdf.CreatePrimInLayer(base, vpath)
        Sdf.CopySpec(layers[l], path, base, vpath)
    moved.append(str(path))


root_spec = base.GetPrimAtPath(root_path)
for child in sorted({c.name for l in looks for c in layers[l].GetPrimAtPath(root_path).nameChildren}):
    place(root_path.AppendChild(child))

# the variant set + its selection on the default prim
vset = root_spec.variantSets.get(VSET) or Sdf.VariantSetSpec(root_spec, VSET)
for l in looks:
    if l not in vset.variants:
        Sdf.VariantSpec(vset, l)
root_spec.variantSetNameList.prependedItems = [VSET]
root_spec.variantSelections[VSET] = authored

# USDC: three.js r186's USDA parser reads `variantSet "x" = {...}` as a property;
# its crate (USDC) parser keeps the /root{looks=red} variant specs.
base_path = os.path.join(work, "root.usdc")
base.Export(base_path)
if os.path.exists(out):
    os.remove(out)
ok = UsdUtils.CreateNewUsdzPackage(Sdf.AssetPath(base_path), out)
print("properties overridden per variant:", overridden)
print("prims moved into variants (fallback):", moved)
print("ok", ok, "->", out, "%.2f MB" % (os.path.getsize(out) / 1e6), "%.1fs" % (time.time() - t0))
print("per-look flat previews:", {k: "%.2f MB" % (v / 1e6) for k, v in sizes.items()},
      "sum %.2f MB" % (sum(sizes.values()) / 1e6))
with zipfile.ZipFile(out) as z:
    for n in z.namelist():
        print("   ", n)
st = Usd.Stage.Open(out)
vs = st.GetDefaultPrim().GetVariantSet(VSET)
print("variant set in package:", vs.GetVariantNames(), "selected:", vs.GetVariantSelection())
for t in temps:
    shutil.rmtree(t, ignore_errors=True)
base.Export(os.path.splitext(out)[0] + "_root.usda")   # for reading
shutil.rmtree(work, ignore_errors=True)
