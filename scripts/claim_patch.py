#!/usr/bin/env python3
"""Repaints the calls-answered claim baked into served images (OG share cards, infographics, rasters inside SVGs) with the live
wording from scripts/site_claims.json. Run from the repo root with the OCR venv described in scripts/ocr_images.py:

  /tmp/ocrenv/bin/python scripts/claim_patch.py                     dry run: every flagged served image, patched copies to /tmp/claim_patch
  /tmp/ocrenv/bin/python scripts/claim_patch.py images/og/pricing.png   dry run for named served images (manifest keys)
  /tmp/ocrenv/bin/python scripts/claim_patch.py --write             write the served bytes in place, then run ocr_images.py + check_seo.py

Targets = served images whose scripts/image_text_manifest.json text trips check_seo's retired calls-answered check (CALLS_100 /
CALLS_EVERY, read leniently because OCR turns "100%" into "1o0%"). In each image, an OCR line that IS the stand-alone claim
(the retired 100-percent calls-answered sentence, with or without "LSA", a trailing period or the "Built for agencies." prefix) is erased (inpainted) and redrawn in Inter
at the same left edge, baseline, height and colour with claim("full") / claim("lsa") / claim("sentence"). Any other line that trips the
check (the claim inside other copy, "every HVAC call answered ...") is reported as MANUAL and left alone: that image needs a bespoke edit.
The dry run writes <name>.png and <name>.before-after.png per image to --out-dir and never touches the repo.
--write saves in the image's own format to the served location: the .b64 sidecar (and the raw file), the raw file, or the n-th raster
embedded in an SVG (<file>.svg#raster<n>)."""
import argparse, base64, io, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_seo as cs
from site_claims import claim
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from rapidocr_onnxruntime import RapidOCR

INTER = "/usr/share/fonts/truetype/sand-box/google/Inter/Inter-VariableFont_opsz,wght.ttf"
WEIGHTS = (500, 600, 700, 800)

def squash(t):
    t = re.sub(r"[^a-z0-9%]", "", t.lower())
    t = re.sub(r"^(?:[1il][o0][o0]|1[o0]{2}|[1il]00)%?(?=of)", "100%", t)
    return re.sub(r"(?<=agencies)[1il][o0][o0]%", "100%", t)

STANDALONE = {  # squashed OCR text of a stand-alone retired line -> claim key that replaces it
    "100%ofcallsansweredwithin30seconds": "full", "100%ofcallsansweredwithin3oseconds": "full",
    "100%oflsacallsansweredwithin30seconds": "lsa", "100%oflsacallsansweredwithin3oseconds": "lsa",
    "builtforagencies100%ofcallsansweredwithin30seconds": "og_footer", "builtforagencies100%ofcallsansweredwithin3oseconds": "og_footer",
}

def flagged(text):
    norm = re.sub(r"(?<![\w.])[1Il][oO0][oO0]\s?%", "100%", text)
    return bool(cs.calls_claim_problems(norm))

def font(size, wt):
    f = ImageFont.truetype(INTER, max(4, int(round(size))))
    f.set_variation_by_axes([min(32, max(14, size)), wt]); return f

def fit(old, ih, iw, density, cut=127):
    """Inter size and weight for the old line: size from the old ink height (clamped by its width), weight from stroke density."""
    best = None
    for wt in WEIGHTS:
        lo, hi = 4.0, 200.0
        for _ in range(18):
            s = (lo + hi) / 2; b = font(s, wt).getbbox(old, anchor="ls")
            lo, hi = (s, hi) if (b[3] - b[1]) < ih else (lo, s)
        f = font(lo, wt); b = f.getbbox(old, anchor="ls"); w = b[2] - b[0]
        if w > iw * 1.06: lo *= iw / w; f = font(lo, wt); b = f.getbbox(old, anchor="ls"); w = b[2] - b[0]  # ink box caught a neighbour
        m = Image.new("L", (int(b[2] - b[0]) + 4, int(b[3] - b[1]) + 4), 0)
        ImageDraw.Draw(m).text((2 - b[0], 2 - b[1]), old, font=f, fill=255, anchor="ls")
        a = np.array(m) > cut; ys_, xs_ = np.where(a); d = a.sum() / max(1, (np.ptp(xs_) + 1) * (np.ptp(ys_) + 1)) if a.any() else 0
        score = abs(d - density) / max(density, 1e-6) + 0.3 * abs(w - iw) / max(iw, 1)
        if best is None or score < best[0]: best = (score, lo, wt)
    return best

def patch_line(arr, quad, old, new):
    xs = [p[0] for p in quad]; ys = [p[1] for p in quad]
    H, W = arr.shape[:2]; pad = 4
    x0, y0, x1, y1 = max(0, int(min(xs)) - pad), max(0, int(min(ys)) - pad), min(W, int(max(xs)) + pad), min(H, int(max(ys)) + pad)
    reg = arr[y0:y1, x0:x1].astype(np.int32)
    ring = np.concatenate([reg[:2].reshape(-1, 3), reg[-2:].reshape(-1, 3), reg[:, :2].reshape(-1, 3), reg[:, -2:].reshape(-1, 3)])
    bg = np.median(ring, axis=0); dist = np.sqrt(((reg - bg) ** 2).sum(2)); ink = dist > 60
    if not ink.any(): return arr, None
    rows = np.where(ink.any(1))[0]; runs = np.split(rows, np.where(np.diff(rows) > 1)[0] + 1)
    cy = (min(ys) + max(ys)) / 2 - y0  # keep only the band of ink rows at the OCR line's centre (drops a neighbouring line)
    run = min(runs, key=lambda r: 0 if r[0] <= cy <= r[-1] else min(abs(r[0] - cy), abs(r[-1] - cy)))
    band = np.zeros_like(ink); band[run[0]:run[-1] + 1] = True; ink = ink & band
    iy, ix = np.where(ink); ix0, iy0, ix1, iy1 = ix.min(), iy.min(), ix.max() + 1, iy.max() + 1
    top = np.argsort(-dist[ink])[: max(5, int(ink.sum() * 0.25))]
    color = tuple(int(v) for v in np.median(reg[ink][top], axis=0))
    density = ink[iy0:iy1, ix0:ix1].sum() / max(1, (iy1 - iy0) * (ix1 - ix0))
    contrast = float(np.sqrt(((np.array(color) - bg) ** 2).sum()))
    _, size, wt = fit(old, iy1 - iy0, ix1 - ix0, density, cut=max(20, min(200, 255 * 60 / max(contrast, 1))))
    mask = np.zeros((H, W), np.uint8); mask[y0:y1, x0:x1] = cv2.dilate(ink.astype(np.uint8) * 255, np.ones((3, 3), np.uint8), iterations=2)
    out = cv2.inpaint(arr, mask, 5, cv2.INPAINT_TELEA)
    im = Image.fromarray(out); d = ImageDraw.Draw(im); f = font(size, wt)
    d.text((x0 + ix0, y0 + iy1), new, font=f, fill=color, anchor="ls")
    nb = f.getbbox(new, anchor="ls")
    return np.array(im), {"old_w": int(ix1 - ix0), "new_w": int(nb[2] - nb[0]), "size": round(size, 1), "weight": wt}

def ocr_lines(ocr, im):
    res, _ = ocr(np.array(im)); lines = [(q, t) for q, t, _ in (res or [])]
    if not any(squash(t) in STANDALONE for _, t in lines):  # small text: read at 2x and scale boxes back
        res2, _ = ocr(np.array(im.resize((im.size[0] * 2, im.size[1] * 2), Image.LANCZOS)))
        lines2 = [([[x / 2, y / 2] for x, y in q], t) for q, t, _ in (res2 or [])]
        if any(squash(t) in STANDALONE for _, t in lines2): lines = lines2
    return lines

def save_bytes(im, fmt):
    b = io.BytesIO()
    if fmt == "WEBP": im.save(b, "WEBP", quality=92, method=6)
    elif fmt == "JPEG": im.save(b, "JPEG", quality=92, optimize=True)
    else: im.save(b, "PNG", optimize=True)
    return b.getvalue()

def write_served(rel, data):
    if "#raster" in rel:
        f, n = rel.split("#raster"); p = cs.ROOT / f; t = p.read_text(); ms = list(cs.SVG_RASTER.finditer(t)); m = ms[int(n)]
        p.write_text(t[: m.start(1)] + base64.b64encode(data).decode() + t[m.end(1):]); return
    p = cs.ROOT / rel; side = p.with_name(p.name + ".b64")
    if side.exists(): side.write_text(base64.b64encode(data).decode() + "\n")
    if p.exists() or not side.exists(): p.write_bytes(data)

def targets(args):
    man = json.loads((cs.ROOT / "scripts/image_text_manifest.json").read_text()); served = cs.served_images()
    if args: return [a for a in args if a in served]
    return [k for k in served if flagged(man.get(k, {}).get("text", ""))]

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("paths", nargs="*"); ap.add_argument("--write", action="store_true")
    ap.add_argument("--out-dir", default="/tmp/claim_patch"); a = ap.parse_args()
    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True); ocr = RapidOCR(); summary = {"patched": [], "manual": [], "nothing_found": []}
    for rel in targets(a.paths):
        raw = cs.image_bytes(rel); src = Image.open(io.BytesIO(raw)); fmt = src.format or "PNG"; im = src.convert("RGB")
        arr = np.array(im); done = []; manual = []
        for quad, txt in ocr_lines(ocr, im):
            key = STANDALONE.get(squash(txt))
            if key:
                new = claim("sentence") if key == "full" and txt.strip().endswith(".") else claim(key)
                arr, info = patch_line(arr, quad, txt.strip(), new)
                if info: done.append({"old": txt, "new": new, **info})
            elif flagged(txt): manual.append(txt)
        name = re.sub(r"[^\w.-]+", "_", rel)
        if done:
            pim = Image.fromarray(arr); pim.save(out / f"{name}.png")
            ba = Image.new("RGB", (im.width, im.height * 2), "white"); ba.paste(im, (0, 0)); ba.paste(pim, (0, im.height)); ba.save(out / f"{name}.before-after.png")
            if a.write: write_served(rel, save_bytes(pim, fmt))
            for dn in done:
                if dn["new_w"] > dn["old_w"] * 1.15: manual.append(f"new wording is {dn['new_w']}px wide vs {dn['old_w']}px: check layout")
        summary["patched" if done and not manual else ("manual" if manual else "nothing_found")].append({"image": rel, "lines": done, "manual": manual})
        tag = "PATCHED" if done else "NO STAND-ALONE LINE"
        print(f"{tag}{' + MANUAL' if manual else ''} {rel}: {len(done)} line(s)" + (f"; manual: {manual}" if manual else ""))
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print(f"claim_patch: {len(summary['patched'])} fully automatic, {len(summary['manual'])} need a bespoke edit, {len(summary['nothing_found'])} no stand-alone claim line found;"
          f" {'WROTE served files: now run ocr_images.py and check_seo.py' if a.write else 'dry run, repo untouched'}; previews in {out}")
