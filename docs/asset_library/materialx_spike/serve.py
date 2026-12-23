"""MaterialX viewer spike: local server for the prototype pages.

    python serve.py [port]          (default 8790)

Serves, all on one origin (no CORS, works in the in-app browser):
    /                 this folder (three_loader.html, ...)
    /steamroller/...  D:/Nextcloud/steamroller/...  (library 'steamroller' root)
    /pipeline/...     D:/Nextcloud/pipeline/...     (library 'pipeline' root)

A file path containing the MaterialX <UDIM> token is answered with the FIRST
tile on disk (1001...), and the header X-Spike-Udim says so: what the API's
/media would have to do (see the spike notes), not a real UDIM viewer.
Read-only, localhost only. Not part of the package.
"""
import functools
import glob
import http.server
import os
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOTS = {
    "/steamroller/": r"D:/Nextcloud/steamroller/",
    "/pipeline/": r"D:/Nextcloud/pipeline/",
}
# Prototype B: a local copy of the official MaterialX Web Viewer build
# (index.html, main.js, JsMaterialXGenShader.js/.wasm/.data, Lights/...),
# downloaded from academysoftwarefoundation.github.io/MaterialX. Not in the repo:
# point MXVIEWER_DIR at it, then open /mxviewer/?geom=...&file=...
if os.environ.get("MXVIEWER_DIR"):
    ROOTS["/mxviewer/"] = os.environ["MXVIEWER_DIR"].rstrip("/\\") + "/"
# Texture proxies (task 5): PNGs made from the EXRs by make_proxies.py, laid
# out like the library (/proxies/pipeline/assets/...). /sanitized/...mtlx?proxy=1
# points the .mtlx at them.
if os.environ.get("PROXY_DIR"):
    ROOTS["/proxies/"] = os.environ["PROXY_DIR"].rstrip("/\\") + "/"
# Baked GLBs (bake_glb.py output folder), and the Asset Library web folder (for
# the vendored <model-viewer> used by glb_view.html).
if os.environ.get("BAKED_DIR"):
    ROOTS["/baked/"] = os.environ["BAKED_DIR"].rstrip("/\\") + "/"
ROOTS["/web/"] = os.path.normpath(os.path.join(
    HERE, "..", "..", "python", "steamroller", "tools", "asset_library", "web")).replace("\\", "/") + "/"
TYPES = {".mtlx": "application/xml", ".glb": "model/gltf-binary", ".exr": "image/x-exr",
         ".wasm": "application/wasm", ".data": "application/octet-stream",
         ".hdr": "image/vnd.radiance", ".tif": "image/tiff", ".tiff": "image/tiff"}


def sanitize_mtlx(text, url_dir, proxy=False):
    """What the API would serve for a published .mtlx (spike, task 2):
    <UDIM> escaped, Autodesk adsk_converter nodes and the input they feed
    dropped, <displacement> dropped, and every relative 'filename' value made an
    absolute URL under `url_dir` (the browser no longer needs the folder
    layout). Returns (text, [fixes])."""
    import posixpath
    import re
    fixes = []
    if "<UDIM>" in text:
        text = text.replace("<UDIM>", "&lt;UDIM&gt;")
        fixes.append("escaped <UDIM>")
    for m in list(re.finditer(r'<adsk_converter[^>]*name="([^"]+)"[\s\S]*?</adsk_converter>', text)):
        text = text.replace(m.group(0), "")
        text = re.sub(r'<input [^>]*nodename="%s"[^>]*/>' % re.escape(m.group(1)), "", text)
        fixes.append("dropped adsk_converter " + m.group(1))
    for m in list(re.finditer(r'<displacement[^>]*name="([^"]+)"[\s\S]*?</displacement>', text)):
        text = text.replace(m.group(0), "")
        text = re.sub(r'<input name="displacementshader"[^>]*nodename="%s"[^>]*/>' % re.escape(m.group(1)), "", text)
        fixes.append("dropped displacement " + m.group(1))

    def absolute(m):
        value = m.group(2)
        if not value.startswith(("/", "http:", "https:")):
            fixes.append("absolute " + value)
            value = posixpath.normpath(posixpath.join(url_dir, value))
        if proxy and value.lower().endswith(".exr") and "/proxies/" in ROOTS:
            value = "/proxies" + value[:-4] + ".png"
            fixes.append("proxy " + value.rsplit("/", 1)[-1])
        return m.group(1) + value + m.group(3)
    text = re.sub(r'(<input [^>]*type="filename"[^>]*value=")([^"]+)(")', absolute, text)

    # color proxies were converted to sRGB (make_proxies.py): say so
    def srgb(m):
        tag = m.group(0)
        cs = re.search(r'colorspace="([^"]*)"', tag)
        if cs and cs.group(1) not in ("none", "raw", "srgb_texture"):
            fixes.append("colorspace %s -> srgb_texture" % cs.group(1))
            return tag.replace(cs.group(0), 'colorspace="srgb_texture"')
        return tag
    if proxy:
        text = re.sub(r'<input [^>]*value="/proxies/[^"]*"[^>]*/>', srgb, text)
    return text, fixes


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        # /sanitized/<library path of a .mtlx>: the .mtlx as the API would serve it
        split = urllib.parse.urlsplit(self.path)
        raw = urllib.parse.unquote(split.path)
        # The official viewer prefixes the .mtlx folder even to absolute texture
        # paths (/sanitized/<dir>//pipeline/...): serve the absolute part.
        if raw.startswith("/sanitized/") and not raw.endswith(".mtlx"):
            self.path = "/" + raw.split("//")[-1].lstrip("/") if "//" in raw else raw[len("/sanitized"):]
            return super().do_GET()
        if raw.startswith("/sanitized/") and raw.endswith(".mtlx"):
            url = raw[len("/sanitized"):]
            full = self.translate_path(url)
            if not os.path.isfile(full):
                self.send_error(404)
                return
            proxy = "proxy=1" in (split.query or "")
            with open(full, encoding="utf-8") as f:
                text, fixes = sanitize_mtlx(f.read(), url.rsplit("/", 1)[0], proxy)
            data = text.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/xml")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Spike-Fixes", "; ".join(fixes)[:4000])
            self.end_headers()
            self.wfile.write(data)
            return
        return super().do_GET()

    def translate_path(self, path):
        raw = urllib.parse.unquote(urllib.parse.urlsplit(path).path)
        for prefix, root in ROOTS.items():
            if raw.startswith(prefix):
                rel = os.path.normpath(raw[len(prefix):]).lstrip("\\/")
                if rel.startswith(".."):
                    return os.path.join(HERE, "__nope__")
                full = os.path.join(root, rel)
                if "<UDIM>" in full:
                    tiles = sorted(glob.glob(full.replace("<UDIM>", "[0-9][0-9][0-9][0-9]")))
                    self._udim = os.path.basename(tiles[0]) if tiles else "none"
                    return tiles[0] if tiles else full
                return full
        return super().translate_path(path)

    def guess_type(self, path):
        return TYPES.get(os.path.splitext(path)[1].lower()) or super().guess_type(path)

    def end_headers(self):
        if getattr(self, "_udim", None):
            self.send_header("X-Spike-Udim", self._udim)
            self._udim = None
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write("%s\n" % (fmt % args))


port = int(sys.argv[1]) if len(sys.argv) > 1 else 8790
print(f"spike server on http://127.0.0.1:{port}/")
http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Handler, directory=HERE)).serve_forever()
