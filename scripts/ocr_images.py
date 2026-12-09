#!/usr/bin/env python3
"""Reads the text inside every served image and records it in scripts/image_text_manifest.json, keyed by served path with the
image's sha256. scripts/check_seo.py scans that text for retired claims. Run it before pushing any new or changed image:
    python3 -m venv /tmp/ocrenv && /tmp/ocrenv/bin/pip install rapidocr-onnxruntime pillow numpy
    /tmp/ocrenv/bin/python scripts/ocr_images.py
Only images whose hash changed are read again. Served bytes = decoded .b64 sidecar if present, else the raw file;
rasters embedded in SVGs are read too, as "<file>.svg#raster<n>".
Each image is read twice, at 1x and at 2x (Dec 9, 2026): the 1x read alone missed small, sloped or blurred text such as the
"Automated Disputes Log" and "Monthly Performance Report" cards on a sloped laptop screen. Entries record
"ocr": "1x+2x" (or "1x-large" for an image whose longest side is over 2600 px, read at 1x only);
check_seo.py treats an entry with neither as unread."""
import base64, io, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import check_seo as cs
from PIL import Image
import numpy as np
from rapidocr_onnxruntime import RapidOCR

OCR_MODE = cs.OCR_MODE
mf = cs.ROOT / "scripts/image_text_manifest.json"
old = json.loads(mf.read_text()) if mf.exists() else {}
imgs = cs.served_images(); ocr = RapidOCR(); out = {}; read = 0
for rel, sha in imgs.items():
    if old.get(rel, {}).get("sha256") == sha and old[rel].get("ocr") in cs.OCR_MODES: out[rel] = old[rel]; continue
    data = cs.image_bytes(rel)  # sidecar, raw file, or a raster embedded in an SVG ("<file>.svg#raster<n>")
    im = Image.open(io.BytesIO(data)).convert("RGB")
    res, _ = ocr(np.array(im)); text = " ".join(r[1] for r in (res or [])); mode = cs.OCR_MODE_LARGE
    if max(im.size) <= 2600:
        mode = OCR_MODE  # 2x pass for small text; very large images are already big enough
        res2, _ = ocr(np.array(im.resize((im.size[0] * 2, im.size[1] * 2), Image.LANCZOS))); text += " || " + " ".join(r[1] for r in (res2 or []))
    out[rel] = {"sha256": sha, "ocr": mode, "text": text}; read += 1
    if read % 20 == 0: print(f"ocr_images: {read} read", flush=True)
mf.write_text(json.dumps(dict(sorted(out.items())), indent=0, ensure_ascii=False) + "\n")
print(f"ocr_images: {len(out)} served images, {read} read, {len(old) - len(set(old) & set(out))} removed")
