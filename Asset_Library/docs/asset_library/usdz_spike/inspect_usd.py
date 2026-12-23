"""Inspect a USD: layers, deps, variants, meshes, material bindings, shader types, textures."""
import sys
from pxr import Usd, UsdGeom, UsdShade, UsdUtils, Sdf

path = sys.argv[1]
stage = Usd.Stage.Open(path)
print("upAxis", UsdGeom.GetStageUpAxis(stage), "mpu", UsdGeom.GetStageMetersPerUnit(stage))
print("defaultPrim", stage.GetDefaultPrim().GetPath() if stage.GetDefaultPrim() else None)
layers, assets, unresolved = UsdUtils.ComputeAllDependencies(Sdf.AssetPath(path))
print("layers", len(layers))
for l in layers:
    print("  L", l.identifier)
print("assets", len(assets))
for a in assets:
    print("  A", a)
print("unresolved", unresolved)
for p in stage.Traverse():
    vs = p.GetVariantSets()
    for n in vs.GetNames():
        print("variantSet", p.GetPath(), n, vs.GetVariantSet(n).GetVariantNames(), "sel=", vs.GetVariantSet(n).GetVariantSelection())
meshes = [p for p in stage.Traverse() if p.IsA(UsdGeom.Mesh)]
print("meshes", len(meshes))
for m in meshes[:30]:
    mat, rel = UsdShade.MaterialBindingAPI(m).ComputeBoundMaterial()
    pur = UsdGeom.Imageable(m).ComputePurpose()
    npts = len(UsdGeom.Mesh(m).GetPointsAttr().Get() or [])
    print("  M", m.GetPath(), "purpose", pur, "pts", npts, "mat", mat.GetPath() if mat else None)
for p in stage.Traverse():
    if p.IsA(UsdShade.Shader):
        sid = UsdShade.Shader(p).GetIdAttr().Get()
        print("  S", p.GetPath(), sid)
# payloads present?
print("has payloads", any(p.HasAuthoredPayloads() for p in stage.TraverseAll()))
