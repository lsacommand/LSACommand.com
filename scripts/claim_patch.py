#!/usr/bin/env python3
"""Repaints the calls-answered claim baked into served images (OG share cards, infographics, rasters inside SVGs) with the live
wording from scripts/site_claims.json. Run from the repo root with the OCR venv described in scripts/ocr_images.py:

  /tmp/ocrenv/bin/python scripts/claim_patch.py                     dry run: every flagged served image, patched copies to /tmp/claim_patch
  /tmp/ocrenv/bin/python scripts/claim_patch.py images/og/pricing.png   dry run for named served images (manifest keys)
  /tmp/ocrenv/bin/python scripts/claim_patch.py --write             write the served bytes in place, then run ocr_images.py + check_seo.py

Targets = served images whose scripts/image_text_manifest.json text trips check_seo's retired calls-answered check (CALLS_100 /
CALLS_EVERY, read leniently because OCR turns "100%" into "1o0%"). In each image, an OCR line that IS the stand-alone claim
(the retired 100-percent calls-answered sentence, with or without "LSA", a trailing period or the "Built for agencies." prefix) is erased (inpainted) and redrawn in Inter
at the same left edge, baseline, height and colour: share images get claim("headline"), everything else claim("proof") (the page carries the
footnote), "Built for agencies." lines claim("og_footer"); the font shrinks (down to 55%) to fit the room on the right. Any other line that trips the
check (the claim inside other copy, "every HVAC call answered ...") is reported as MANUAL and left alone: that image needs a bespoke edit.
The dry run writes <name>.png and <name>.before-after.png per image to --out-dir and never touches the repo.
--write saves in the image's own format to the served location: the .b64 sidecar (created if missing; the raw file is left for
decode-b64.mjs to overwrite at build), or the n-th raster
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

STANDALONE = {  # squashed OCR text of a stand-alone retired line -> what replaces it ("claim" = headline on share images, proof elsewhere)
    "100%ofcallsansweredwithin30seconds": "claim", "100%ofcallsansweredwithin3oseconds": "claim",
    "100%oflsacallsansweredwithin30seconds": "claim", "100%oflsacallsansweredwithin3oseconds": "claim",
    "builtforagencies100%ofcallsansweredwithin30seconds": "og_footer", "builtforagencies100%ofcallsansweredwithin3oseconds": "og_footer",
}
OVERRIDES_PATH = Path(__file__).resolve().parent / "claim_patch_overrides.json"
OVERRIDES = {k: v for k, v in (json.loads(OVERRIDES_PATH.read_text()) if OVERRIDES_PATH.exists() else {}).items() if k != '_doc'}  # image -> [{"match": squashed OCR text, "new": text}]

def social(rel):
    """Share images (OG cards, video thumbnails) travel without the page footnote, so they get the headline, never the starred proof line."""
    b = rel.split("#")[0].rsplit("/", 1)[-1]
    return "/og/" in rel or rel.startswith("images/og") or b.startswith(("blog-", "og-")) or b.endswith(("-og.png", "-og.jpg")) or "thumbnail" in b

def replacement(rel, key, old):
    if key == "og_footer": return claim("og_footer")
    if social(rel): return claim("headline")
    return claim("proof") + ("." if old.strip().endswith(".") else "")

def flagged(text):
    norm = re.sub(r"(?<![\w.])[1Il][oO0][oO0]\s?%", "100%", text)
    return any(not lab.startswith("97.7% claim without") for _, lab, _ in cs.calls_claim_problems(norm))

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

def patch_line(arr, quad, old, new, align="left"):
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
    # Room on the right: up to the next ink in this text band (a card, a box edge) or the image margin.
    ax0, ay0, ay1, ax1 = x0 + ix0, y0 + iy0, y0 + iy1, x0 + ix1
    rowband = arr[max(0, ay0 - 2):min(H, ay1 + 2)].astype(np.int32)
    cols = np.sqrt(((rowband - bg) ** 2).sum(2)).max(0) > 60
    margin = max(16, int(W * 0.03)); need = max(18, int((iy1 - iy0) * 1.2))
    limit = W - margin; gap = 0
    for xx in range(ax1 + 1, W):
        if cols[xx]:
            if gap > need: limit = xx - 14; break
            gap = 0
        else: gap += 1
    left = margin; gap = 0
    for xx in range(ax0 - 1, -1, -1):
        if cols[xx]:
            if gap > need: left = xx + 14; break
            gap = 0
        else: gap += 1
    cx = (ax0 + ax1) / 2
    room = int(2 * min(cx - left, limit - cx)) if align == "center" else limit - ax0
    f = font(size, wt); nb = f.getbbox(new, anchor="ls"); nw = nb[2] - nb[0]; scale = 1.0
    while nw > room and scale > 0.55:  # font() rounds to whole pixels, so step down until it really fits
        scale = max(0.55, min(scale - 0.01, room / nw * scale)); f = font(size * scale, wt); nb = f.getbbox(new, anchor="ls"); nw = nb[2] - nb[0]
    im = Image.fromarray(out); d = ImageDraw.Draw(im)
    d.text((int(cx - nw / 2) if align == "center" else ax0, ay1), new, font=f, fill=color, anchor="ls")
    return np.array(im), {"old_w": int(ix1 - ix0), "new_w": int(nw), "room": int(room), "scale": round(scale, 2), "size": round(size * scale, 1), "weight": wt}

def ocr_lines(ocr, im, force2x=False):
    res, _ = ocr(np.array(im)); lines = [(q, t) for q, t, _ in (res or [])]
    if force2x or not any(squash(t) in STANDALONE for _, t in lines):  # small text: read at 2x and scale boxes back
        res2, _ = ocr(np.array(im.resize((im.size[0] * 2, im.size[1] * 2), Image.LANCZOS)))
        lines2 = [([[x / 2, y / 2] for x, y in q], t) for q, t, _ in (res2 or [])]
        if force2x or any(squash(t) in STANDALONE for _, t in lines2): lines = lines2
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
    # Always the .b64 sidecar: the GitHub text-only push API cannot carry image bytes, and decode-b64.mjs restores the file at build time.
    side.write_text(base64.b64encode(data).decode() + "\n")

def targets(args):
    man = json.loads((cs.ROOT / "scripts/image_text_manifest.json").read_text()); served = cs.served_images()
    if args: return [a for a in args if a in served]
    return [k for k in served if flagged(man.get(k, {}).get("text", ""))]

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("paths", nargs="*"); ap.add_argument("--write", action="store_true")
    ap.add_argument("--out-dir", default="/tmp/claim_patch"); a = ap.parse_args()
    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True); ocr = RapidOCR(); summary = {"patched": [], "manual": [], "nothing_found": []}
    for rel in targets(a.paths) if a.paths else sorted(set(targets([])) | set(k for k in OVERRIDES if k in cs.served_images())):
        raw = cs.image_bytes(rel); src = Image.open(io.BytesIO(raw)); fmt = src.format or "PNG"; im = src.convert("RGB")
        arr = np.array(im); done = []; manual = []
        ovr = OVERRIDES.get(rel, []); lines = ocr_lines(ocr, im, force2x=bool(ovr)); used = set()
        inside = lambda q, b: b[0] <= sum(p[0] for p in q) / 4 <= b[2] and b[1] <= sum(p[1] for p in q) / 4 <= b[3]
        for o in ovr:
            hit = [i for i, (q, _) in enumerate(lines) if i not in used and inside(q, o["box"])]
            if not hit: manual.append(f"override box {o['box']} found no text"); continue
            xs = [p[0] for i in hit for p in lines[i][0]]; ys = [p[1] for i in hit for p in lines[i][0]]
            quad = [[min(xs), min(ys)], [max(xs), min(ys)], [max(xs), max(ys)], [min(xs), max(ys)]]
            old = " ".join(lines[i][1].strip() for i in hit); used |= set(hit)
            arr, info = patch_line(arr, quad, old, o["new"], o.get("align", "left"))
            if info: done.append({"old": old, "new": o["new"], **info})
        for i, (quad, txt) in enumerate(lines):
            if i in used: continue
            key = STANDALONE.get(squash(txt))
            if key:
                new = replacement(rel, key, txt)
                arr, info = patch_line(arr, quad, txt.strip(), new)
                if info: done.append({"old": txt, "new": new, **info})
            elif flagged(txt): manual.append(txt)
        name = re.sub(r"[^\w.-]+", "_", rel)
        if done:
            pim = Image.fromarray(arr); pim.save(out / f"{name}.png")
            ba = Image.new("RGB", (im.width, im.height * 2), "white"); ba.paste(im, (0, 0)); ba.paste(pim, (0, im.height)); ba.save(out / f"{name}.before-after.png")
            if a.write: write_served(rel, save_bytes(pim, fmt))
            for dn in done:
                if dn["new_w"] > dn["room"] + 2: manual.append(f"new wording is {dn['new_w']}px wide, room {dn['room']}px: check layout")
        summary["patched" if done and not manual else ("manual" if manual else "nothing_found")].append({"image": rel, "lines": done, "manual": manual})
        tag = "PATCHED" if done else "NO STAND-ALONE LINE"
        print(f"{tag}{' + MANUAL' if manual else ''} {rel}: {len(done)} line(s)" + (f"; manual: {manual}" if manual else ""))
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print(f"claim_patch: {len(summary['patched'])} fully automatic, {len(summary['manual'])} need a bespoke edit, {len(summary['nothing_found'])} no stand-alone claim line found;"
          f" {'WROTE served files: now run ocr_images.py and check_seo.py' if a.write else 'dry run, repo untouched'}; previews in {out}")
