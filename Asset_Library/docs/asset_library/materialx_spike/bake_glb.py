"""MaterialX mini-spike: "bake" a published look into a self-contained GLB.

    python bake_glb.py <geometry.glb> <material.mtlx> <out.glb> [size] [report.json]

Reads the .mtlx, follows the surface shader's inputs to the images they come
from, makes browser textures with oiiotool (Arnold's), and writes a GLB with
the geometry, a glTF PBR material and the textures embedded: one file that
<model-viewer>, three.js, Blender, Unreal... open as is.

This is a TEXTURE-BASED conversion, not a render bake. It handles the graphs
our looks use:
    image / tiledimage                     -> a texture (first UDIM tile)
    separate3 / separate4 / extract        -> one channel of an image
    multiply(color image, channel)         -> multiplied into one texture (diffuse x AO)
    normalmap(image)                       -> normalTexture
    constant values                        -> glTF factors
Anything else (noise, ramps, mixes of textures...) is reported in
`needs_render_bake`: those looks need a real bake (Blender / Cycles, or
MaterialX's texture baker), which this spike does not do.

Shaders: open_pbr_surface, standard_surface, UsdPreviewSurface, gltf_pbr.
Color textures are converted to sRGB (EXR / linear / ACEScg treated as linear
sRGB, an approximation: no OCIO); data textures stay linear. Missing normals
are computed (smooth, area weighted) so normal maps work. Not part of the
package.
"""
import glob
import json
import os
import struct
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

import numpy as np

OIIO = os.environ.get("OIIOTOOL", r"C:/Program Files/Autodesk/bin/oiiotool.exe")

# shader input names -> glTF slot
SLOTS = {
    "open_pbr_surface": {"base_color": "base", "specular_roughness": "rough", "base_metalness": "metal",
                         "geometry_normal": "normal", "emission_color": "emissive", "geometry_opacity": "opacity"},
    "standard_surface": {"base_color": "base", "specular_roughness": "rough", "metalness": "metal",
                         "normal": "normal", "emission_color": "emissive", "opacity": "opacity"},
    "UsdPreviewSurface": {"diffuseColor": "base", "roughness": "rough", "metallic": "metal",
                          "normal": "normal", "emissiveColor": "emissive", "opacity": "opacity"},
    "gltf_pbr": {"base_color": "base", "roughness": "rough", "metallic": "metal", "normal": "normal",
                 "emissive": "emissive", "alpha": "opacity"},
}
DEFAULTS = {"base": [0.8, 0.8, 0.8], "rough": 0.3, "metal": 0.0}
CHANNEL = {"outr": 0, "outg": 1, "outb": 2, "outa": 3, "outx": 0, "outy": 1, "outz": 2, "outw": 3}
LINEAR_SPACES = ("none", "raw", "")


# --------------------------------------------------------------------------- mtlx
class Look:
    def __init__(self, path):
        self.path, self.dir = path, os.path.dirname(os.path.abspath(path))
        text = open(path, encoding="utf-8").read().replace("<UDIM>", "&lt;UDIM&gt;")
        self.root = ET.fromstring(text)
        self.unsupported = []

    def find(self, name, scope=None):
        for s in ([scope] if scope is not None else []) + [self.root]:
            for el in s:
                if el.get("name") == name:
                    return el
        return None

    def shader(self):
        mat = next((e for e in self.root if e.tag == "surfacematerial"), None)
        if mat is None:
            raise SystemExit("no surfacematerial in " + self.path)
        inp = next(i for i in mat if i.get("name") == "surfaceshader")
        node = self.find(inp.get("nodename"))
        return mat.get("name"), node

    def resolve(self, inp, scope=None):
        """An <input>'s source as an expression tuple."""
        if inp.get("nodegraph"):
            graph = self.find(inp.get("nodegraph"))
            out = next(o for o in graph if o.tag == "output" and o.get("name") == inp.get("output"))
            return self.node(out.get("nodename"), out.get("output"), graph)
        if inp.get("nodename"):
            return self.node(inp.get("nodename"), inp.get("output"), scope)
        if inp.get("interfacename") and scope is not None:   # nodegraph input
            return self.resolve(next(i for i in scope if i.get("name") == inp.get("interfacename")))
        value = inp.get("value")
        if value is None:
            return None
        nums = [float(x) for x in value.replace(",", " ").split()] if inp.get("type") != "filename" else None
        return ("const", nums if nums and len(nums) > 1 else (nums[0] if nums else value))

    def input(self, node, name, scope):
        inp = next((i for i in node if i.tag == "input" and i.get("name") == name), None)
        return self.resolve(inp, scope) if inp is not None else None

    def node(self, name, output, scope):
        el = self.find(name, scope)
        if el is None:
            return ("missing", name)
        tag = el.tag
        if tag in ("image", "tiledimage"):
            f = next(i for i in el if i.get("name") == "file")
            return ("image", self.file(f.get("value")), f.get("colorspace") or "", el.get("type"))
        if tag in ("separate2", "separate3", "separate4"):
            return ("channel", self.input(el, "in", scope), CHANNEL.get(output, 0))
        if tag == "extract":
            idx = self.input(el, "index", scope)
            return ("channel", self.input(el, "in", scope), int(idx[1]) if idx else 0)
        if tag == "multiply":
            return ("mul", self.input(el, "in1", scope), self.input(el, "in2", scope))
        if tag == "normalmap":
            return ("normalmap", self.input(el, "in", scope))
        self.unsupported.append(f"{tag} {name}")
        return ("unsupported", tag)

    def file(self, value):
        p = os.path.normpath(os.path.join(self.dir, value.replace("\\", "/")))
        if "<UDIM>" in p:
            before, _, after = p.partition("<UDIM>")
            tiles = sorted(glob.glob(glob.escape(before) + "[0-9]" * 4 + glob.escape(after)))
            p = tiles[0] if tiles else p
        return p


# --------------------------------------------------------------------------- textures
def oiio(args, log):
    t = time.time()
    r = subprocess.run([OIIO] + args, capture_output=True, text=True)
    log.append({"cmd": " ".join(os.path.basename(a) if os.path.isfile(a) else a for a in args),
                "ms": int((time.time() - t) * 1000), "err": r.stderr.strip()[:200]})
    if r.returncode:
        raise RuntimeError(r.stderr)


def to_srgb(colorspace, path):
    return path.lower().endswith((".exr", ".hdr")) or colorspace.lower() not in ("srgb_texture", "srgb", "") \
        and colorspace.lower() not in LINEAR_SPACES


def bake_textures(slots, size, tmp, log, report):
    """{slot: expression} -> glTF material dict + [(image bytes, mime)]."""
    images, mat = [], {"pbrMetallicRoughness": {}}
    pbr = mat["pbrMetallicRoughness"]

    def add(path, mime):
        images.append((open(path, "rb").read(), mime))
        return {"index": len(images) - 1}

    rs = ["--resize", f"{size}x{size}"]
    base = slots.get("base")
    if base and base[0] == "const":
        pbr["baseColorFactor"] = list(base[1])[:3] + [1.0]
    elif base and base[0] in ("image", "mul"):
        out, args = os.path.join(tmp, "base.jpg"), []
        img = base if base[0] == "image" else base[1]
        if img is None or img[0] != "image":
            report["needs_render_bake"].append(f"base color: {base}")
        else:
            args = [img[1], "--ch", "R,G,B"] + rs
            if base[0] == "mul" and base[2] and base[2][0] == "channel" and base[2][1][0] == "image":
                c = base[2][2]
                args += [base[2][1][1], "--ch", f"{c},{c},{c}"] + rs + ["--chnames", "R,G,B", "--mul"]
                report["notes"].append(f"base color = color x channel {c} of {os.path.basename(base[2][1][1])} (AO multiplied in)")
            elif base[0] == "mul":
                report["needs_render_bake"].append(f"base color multiply by {base[2]}")
            if to_srgb(img[2], img[1]):
                args += ["--colorconvert", "linear", "sRGB"]
            oiio(args + ["-d", "uint8", "-o", out], log)
            pbr["baseColorTexture"] = add(out, "image/jpeg")
    rough, metal = slots.get("rough"), slots.get("metal")
    if rough and rough[0] == "const":
        pbr["roughnessFactor"] = float(rough[1])
    if metal and metal[0] == "const":
        pbr["metallicFactor"] = float(metal[1])
    elif not metal:
        pbr["metallicFactor"] = DEFAULTS["metal"]
    rt = rough if rough and rough[0] == "channel" and rough[1][0] == "image" else None
    mt = metal if metal and metal[0] == "channel" and metal[1][0] == "image" else None
    if rt or mt:
        # glTF metallicRoughness: G = roughness, B = metallic
        out = os.path.join(tmp, "mr.png")
        args = []
        args += ([rt[1][1], "--ch", f"{rt[2]}"] + rs + ["--chnames", "G"]) if rt else \
                ["--pattern", f"constant:color={pbr.get('roughnessFactor', DEFAULTS['rough'])}", f"{size}x{size}", "1", "--chnames", "G"]
        args += ([mt[1][1], "--ch", f"{mt[2]}"] + rs + ["--chnames", "B"]) if mt else \
                ["--pattern", f"constant:color={pbr.get('metallicFactor', DEFAULTS['metal'])}", f"{size}x{size}", "1", "--chnames", "B"]
        args += ["--chappend", "--ch", "R=1.0,G,B"]
        oiio(args + ["-d", "uint8", "-o", out], log)
        pbr["metallicRoughnessTexture"] = add(out, "image/png")
        pbr["roughnessFactor"], pbr["metallicFactor"] = 1.0, 1.0
    for name, s in (("roughness", rough), ("metalness", metal)):
        if s and s[0] not in ("const", "channel"):
            report["needs_render_bake"].append(f"{name}: {s[0]}")
    normal = slots.get("normal")
    if normal and normal[0] == "normalmap" and normal[1] and normal[1][0] == "image":
        out = os.path.join(tmp, "normal.png")
        oiio([normal[1][1], "--ch", "R,G,B"] + rs + ["-d", "uint8", "-o", out], log)
        mat["normalTexture"] = add(out, "image/png")
    elif normal:
        report["needs_render_bake"].append(f"normal: {normal[0]}")
    em = slots.get("emissive")
    if em and em[0] == "const" and isinstance(em[1], list) and any(em[1]):
        mat["emissiveFactor"] = em[1][:3]
    return mat, images


# --------------------------------------------------------------------------- glb
def read_glb(path):
    d = open(path, "rb").read()
    n = struct.unpack_from("<I", d, 12)[0]
    j = json.loads(d[20:20 + n])
    off = 20 + n
    bin_ = d[off + 8: off + 8 + struct.unpack_from("<I", d, off)[0]] if off < len(d) else b""
    return j, bytearray(bin_)


def write_glb(path, j, bin_):
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    bin_ += b"\0" * (-len(bin_) % 4)
    total = 12 + 8 + len(js) + 8 + len(bin_)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(bin_), 0x004E4942) + bytes(bin_))


def add_view(j, bin_, data, target=None):
    bin_ += b"\0" * (-len(bin_) % 4)
    view = {"buffer": 0, "byteOffset": len(bin_), "byteLength": len(data)}
    if target:
        view["target"] = target
    bin_ += data
    j.setdefault("bufferViews", []).append(view)
    return len(j["bufferViews"]) - 1


def accessor_array(j, bin_, idx):
    a = j["accessors"][idx]
    v = j["bufferViews"][a["bufferView"]]
    comps = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    dtype = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[a["componentType"]]
    start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    arr = np.frombuffer(bytes(bin_[start:start + a["count"] * comps * np.dtype(dtype).itemsize]), dtype=dtype)
    return arr.reshape(-1, comps) if comps > 1 else arr


def ensure_normals(j, bin_, report):
    for mesh in j.get("meshes", []):
        for prim in mesh["primitives"]:
            if "NORMAL" in prim["attributes"] or "indices" not in prim:
                continue
            pos = accessor_array(j, bin_, prim["attributes"]["POSITION"]).astype(np.float64)
            tri = accessor_array(j, bin_, prim["indices"]).astype(np.int64).reshape(-1, 3)
            fn = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
            n = np.zeros_like(pos)
            for k in range(3):
                np.add.at(n, tri[:, k], fn)
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
            view = add_view(j, bin_, n.astype(np.float32).tobytes(), 34962)
            j["accessors"].append({"bufferView": view, "componentType": 5126, "count": len(n), "type": "VEC3"})
            prim["attributes"]["NORMAL"] = len(j["accessors"]) - 1
            report["notes"].append(f"computed normals for mesh {mesh.get('name', '')}")


def main():
    geom, mtlx, out = sys.argv[1], sys.argv[2], sys.argv[3]
    size = int(sys.argv[4]) if len(sys.argv) > 4 else 1024
    report_path = sys.argv[5] if len(sys.argv) > 5 else None
    t0 = time.time()
    report = {"geometry": geom, "mtlx": mtlx, "size": size, "needs_render_bake": [], "notes": [], "oiiotool": []}
    look = Look(mtlx)
    mat_name, shader = look.shader()
    mapping = SLOTS.get(shader.tag)
    if not mapping:
        raise SystemExit(f"unsupported shader {shader.tag}")
    slots = {}
    for inp in shader:
        if inp.tag == "input" and inp.get("name") in mapping:
            slots[mapping[inp.get("name")]] = look.resolve(inp)
    report["shader"], report["material"] = shader.tag, mat_name
    report["slots"] = {k: str(v)[:160] for k, v in slots.items()}
    with tempfile.TemporaryDirectory() as tmp:
        material, images = bake_textures(slots, size, tmp, report["oiiotool"], report)
    report["needs_render_bake"] += look.unsupported
    j, bin_ = read_glb(geom)
    ensure_normals(j, bin_, report)
    material["name"] = mat_name
    material["extras"] = {"source_mtlx": os.path.basename(mtlx), "baked_by": "bake_glb.py (spike)"}
    j["images"], j["textures"], j["samplers"] = [], [], [{"magFilter": 9729, "minFilter": 9987}]
    for data, mime in images:
        view = add_view(j, bin_, data)
        j["images"].append({"bufferView": view, "mimeType": mime})
        j["textures"].append({"source": len(j["images"]) - 1, "sampler": 0})
    j["materials"] = [material]
    for mesh in j.get("meshes", []):
        for prim in mesh["primitives"]:
            prim["material"] = 0
    j["buffers"] = [{"byteLength": len(bin_) + (-len(bin_) % 4)}]
    write_glb(out, j, bin_)
    report["out"], report["out_bytes"] = out, os.path.getsize(out)
    report["textures_bytes"] = [len(d) for d, _ in images]
    report["seconds"] = round(time.time() - t0, 2)
    if report_path:
        json.dump(report, open(report_path, "w"), indent=2)
    print(json.dumps({k: report[k] for k in ("shader", "slots", "needs_render_bake", "notes", "out_bytes",
                                             "textures_bytes", "seconds")}, indent=2))


if __name__ == "__main__":
    main()
