"""
Very lightweight watermark helpers:
- image: encode a short hash into the LSBs of the blue channel for first N pixels
- video/audio: just copy input to output (placeholder)
- text: append zero-width watermark of the hash
"""
import os
from utils import file_sha256

def _wm_image(path: str, out_path: str, tag: str):
    from PIL import Image
    import numpy as np

    img = Image.open(path).convert("RGB")
    arr = np.array(img)
    hsh = tag or file_sha256(path)
    bits = "".join(f"{int(b,16):04b}" for b in hsh[:16])  # 64 bits

    h, w, _ = arr.shape
    idx = 0
    for y in range(h):
        for x in range(w):
            if idx >= len(bits):
                break
            # modify blue channel LSB
            b = arr[y, x, 2]
            b = (b & ~1) | int(bits[idx])
            arr[y, x, 2] = b
            idx += 1
        if idx >= len(bits):
            break

    Image.fromarray(arr).save(out_path)

def _wm_text(path: str, out_path: str, tag: str):
    zwm_map = {"0":"\u200b", "1":"\u200c"}  # zero-width space / non-joiner
    h = tag or file_sha256(path)
    bits = "".join(f"{int(c,16):04b}" for c in h[:16])
    with open(path, "r", encoding="utf-8", errors="ignore") as fp:
        txt = fp.read()
    wm = "".join(zwm_map[b] for b in bits)
    with open(out_path, "w", encoding="utf-8") as fp:
        fp.write(txt + "\n" + wm)

def watermark_file(path: str, content_type: str, tag: str = None) -> str:
    base = os.path.basename(path)
    name, ext = os.path.splitext(base)
    out = os.path.join(os.path.dirname(path), f"wm_{name}{ext}")
    if content_type == "image":
        try:
            _wm_image(path, out, tag)
            return out
        except Exception:
            return path  # fallback
    elif content_type == "text":
        try:
            _wm_text(path, out, tag)
            return out
        except Exception:
            return path
    else:
        # For video/audio: placeholder = copy
        import shutil
        try:
            shutil.copy(path, out)
            return out
        except Exception:
            return path
