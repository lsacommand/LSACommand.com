#!/usr/bin/env python3
"""Reads the text inside every served image and records it in scripts/image_text_manifest.json, keyed by served path with the
image's sha256. scripts/check_seo.py scans that text for retired claims. Run it before pushing any new or changed image:
    python3 -m venv /tmp/ocrenv && /tmp/ocrenv/bin/pip install rapidocr-onnxruntime pillow numpy
    /tmp/ocrenv/bin/python scripts/ocr_images.py
Only images whose hash changed are read again. Served bytes = decoded .b64 sidecar if present, else the raw file;
rasters embedded in SVGs are read too, as "<file>.svg#raster<n>"."""
import base64, io, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import check_seo as cs
from PIL import Image
import numpy as np
from rapidocr_onnxruntime import RapidOCR

mf = cs.ROOT / "scripts/image_text_manifest.json"
old = json.loads(mf.read_text()) if mf.exists() else {}
imgs = cs.served_images(); ocr = RapidOCR(); out = {}; read = 0
for rel, sha in imgs.items():
    if old.get(rel, {}).get("sha256") == sha: out[rel] = old[rel]; continue
    data = cs.image_bytes(rel)  # sidecar, raw file, or a raster embedded in an SVG ("<file>.svg#raster<n>")
    res, _ = ocr(np.array(Image.open(io.BytesIO(data)).convert("RGB")))
    out[rel] = {"sha256": sha, "text": " ".join(r[1] for r in (res or []))}; read += 1
mf.write_text(json.dumps(dict(sorted(out.items())), indent=0, ensure_ascii=False) + "\n")
print(f"ocr_images: {len(out)} served images, {read} read, {len(old) - len(set(old) & set(out))} removed")
