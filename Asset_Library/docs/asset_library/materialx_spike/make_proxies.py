"""1024px PNG proxies of EXR maps with oiiotool (spike, task 5): color maps -> sRGB, data maps linear."""
import os, subprocess, sys, time
OIIO = r"C:/Program Files/Autodesk/bin/oiiotool.exe"
src_root, dst_root, size = sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "1024"
COLOR = ("diffuse", "basecolor", "base_color", "albedo", "color")
for dirpath, _, files in os.walk(src_root):
    for f in files:
        if not f.lower().endswith(".exr"):
            continue
        src = os.path.join(dirpath, f)
        dst = os.path.join(dst_root, os.path.relpath(src, src_root))[:-4] + ".png"
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        info = subprocess.run([OIIO, "--info", "-v", src], capture_output=True, text=True).stdout
        chans = info.split("channel list:")[1].splitlines()[0].replace(" ", "").split(",") if "channel list:" in info else []
        ch = ["--ch", "R,G,B"] if {"R", "G", "B"} <= set(chans) else (["--ch", chans[0]] if chans else [])
        color = any(k in f.lower() for k in COLOR)
        cmd = [OIIO, src] + ch + ["--resize", f"{size}x{size}"] + (["--colorconvert", "linear", "sRGB"] if color else []) + ["-d", "uint8", "-o", dst]
        t = time.time(); r = subprocess.run(cmd, capture_output=True, text=True)
        print(f"{f:28} {','.join(chans):8} {os.path.getsize(src)/2**20:6.1f} MB -> {os.path.getsize(dst)/2**20:5.2f} MB  {int((time.time()-t)*1000):5d} ms  {'sRGB' if color else 'linear'} {r.stderr.strip()[:80]}")
