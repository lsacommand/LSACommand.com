#!/usr/bin/env python3
"""Fill the dollars-credited figure into the Google LSA credit approval rate study (quick swap).

The study is built dollar-first: the title, H1, first paragraph, first key figure, meta and social
descriptions, OG image, FAQ, Dataset schema and blog card all carry tokens:
  [CREDIT_DOLLARS]        full figure, e.g. $184,320
  [CREDIT_DOLLARS_SHORT]  short figure for the <title>/card, e.g. $184K
  [CREDIT_DOLLARS_NUM]    plain number for schema, e.g. 184320
  [CREDIT_DOLLARS_DEF]    one-sentence definition for the methodology list
The /p/ preview shows "$[amount pending]" / "$[pending]" in the same places.
While any token or the CREDIT_DOLLARS_PENDING marker remains, scripts/scheduled_publish.py holds
the post (and the live-page patches tied to it) and scripts/check_seo.py fails if one reaches a live page.

Usage (run from the repo root):
  python3 scripts/fill_credit_dollars.py 184320            # default definition: approved credit requests only, not automatic credits
  python3 scripts/fill_credit_dollars.py 184320 --definition "..."   # only if the data team says the figure covers something else
There is no automatic rate-first fallback: the dollar figure is the headline (Dec 8, 2026 decision).
If the owner ever decides to publish without it, the last rate-first version of the study is in commit a2c7306.
Then re-run the 10/10 review, python3 scripts/check_seo.py, and push.

Share image: Facebook, LinkedIn and X do not render an .svg og:image, and check_seo.py fails a live page whose social image is an .svg.
So after the dollar fill this script renders the filled -og.svg to a 1200x630 PNG (headless Chrome, then rsvg-convert, then cairosvg),
writes it as the -og.png.b64 sidecar that decode-b64.mjs turns into the PNG at build time, points og:image, twitter:image and the
Article/ImageObject schema at the .png, and removes the now-unused -og.svg. It does this for the scheduled post and the /p/ preview.
After it runs, refresh the image text record with: /tmp/ocrenv/bin/python scripts/ocr_images.py (see the header of that script)."""
import argparse, base64, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

SLUG = "google-local-services-ads-credit-approval-rate"; TOK = "c6fpBxUtVthioHXUVhfejLDz"
DIRS = [Path("_scheduled") / SLUG, Path("p") / TOK / SLUG]
FILES = [d / n for d in DIRS for n in ("index.html", f"{SLUG}-og.svg")]
SCHED = Path("_scheduled/schedule.json")
# Dec 8, 2026: the data team's 10:02 AM email covers credit requests only (13,967 requests, 1,570 approved, 11.2%).
# Label the dollar figure as approved credit requests, not automatic credits, unless the data team later says otherwise.
DEFAULT_DEF = "the dollar value of the 1,570 approved credit requests over the same 365 days. It covers approved credit requests only, not automatic credits."
MARKER = re.compile(r"<!-- CREDIT_DOLLARS_PENDING:.*?-->", re.S)
PREVIEW = {"$[amount pending]": "[CREDIT_DOLLARS]", "$[pending]": "[CREDIT_DOLLARS_SHORT]",
           "the dollar value of the approved credit requests over the same 365 days. The exact definition is being confirmed.": "[CREDIT_DOLLARS_DEF]"}

def render_og_png(svg: Path) -> bytes:
    """Render a 1200x630 PNG from the filled share-image SVG. Tries headless Chrome, then rsvg-convert, then cairosvg.
    A renderer that is missing, fails or returns a too-small file is skipped and the next one is tried."""
    def chrome(out: Path) -> bytes:
        for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
            exe = shutil.which(name)
            if not exe: continue
            html = out.parent / "og.html"
            html.write_text(f'<!doctype html><meta charset="utf-8"><style>html,body{{margin:0;background:#07243A}}img{{display:block}}</style><img src="{svg.resolve().as_uri()}" width="1200" height="630">')
            subprocess.run([exe, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1", "--window-size=1200,630",
                            f"--screenshot={out}", html.as_uri()], check=True, capture_output=True, timeout=120)
            return out.read_bytes()
        raise FileNotFoundError("no Chrome or Chromium on PATH")
    def rsvg(out: Path) -> bytes:
        if not shutil.which("rsvg-convert"): raise FileNotFoundError("rsvg-convert not installed")
        subprocess.run(["rsvg-convert", "-w", "1200", "-h", "630", "-o", str(out), str(svg)], check=True, capture_output=True, timeout=120); return out.read_bytes()
    def cairo(out: Path) -> bytes:
        import cairosvg
        cairosvg.svg2png(url=str(svg), write_to=str(out), output_width=1200, output_height=630); return out.read_bytes()
    problems = []
    with tempfile.TemporaryDirectory() as tmp:  # removed, with the render files, when the block ends
        for name, fn in (("chrome", chrome), ("rsvg-convert", rsvg), ("cairosvg", cairo)):
            try:
                data = fn(Path(tmp) / f"og-{name}.png")
                from PIL import Image; import io
                if not data.startswith(b"\x89PNG\r\n\x1a\n"): problems.append(f"{name}: output is not a PNG"); continue
                if Image.open(io.BytesIO(data)).size != (1200, 630): problems.append(f"{name}: output is not 1200x630"); continue
                if len(data) > 5000: return data
                problems.append(f"{name}: output too small")
            except Exception as ex: problems.append(f"{name}: {ex.__class__.__name__}: {str(ex).strip()[:120]}")
    sys.exit("no SVG renderer worked (" + "; ".join(problems) + "): install google-chrome, rsvg-convert or cairosvg, or render the -og.svg to a 1200x630 PNG by hand")

def svg_og_to_png():
    """Filled -og.svg -> -og.png.b64 sidecar; repoint og:image, twitter:image and schema images; delete the SVG."""
    from PIL import Image
    import io
    for d in DIRS:
        svg = d / f"{SLUG}-og.svg"
        if not svg.exists(): continue
        data = render_og_png(svg); im = Image.open(io.BytesIO(data)).convert("RGB")
        if im.size != (1200, 630): sys.exit(f"{svg}: rendered {im.size}, expected 1200x630")
        buf = io.BytesIO(); im.save(buf, "PNG", optimize=True)
        (d / f"{SLUG}-og.png.b64").write_text(base64.b64encode(buf.getvalue()).decode())
        idx = d / "index.html"; t = idx.read_text(); n = t.count(f"{SLUG}-og.svg")
        if n < 3: sys.exit(f"{idx}: expected og:image, twitter:image and schema references to {SLUG}-og.svg, found {n}")
        t = t.replace(f"{SLUG}-og.svg", f"{SLUG}-og.png")
        t = re.sub(r'(<meta property="og:image:type" content=")image/svg\+xml(")', r'\1image/png\2', t)
        idx.write_text(t); svg.unlink()
        print(f"{d}: share image rendered to {SLUG}-og.png.b64 ({len(buf.getvalue())//1024} KB), SVG removed")

def fmt(n):
    full = f"${n:,}"
    short = f"${n/1e6:.1f}M" if n >= 1_000_000 else (f"${round(n/1000):,}K" if n >= 10_000 else full)
    return full, short

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("amount", type=int); ap.add_argument("--definition", default=DEFAULT_DEF, help="what the figure covers; the default says approved credit requests only, not automatic credits")
    a = ap.parse_args()
    if a.amount <= 0: sys.exit("amount must be a positive whole-dollar figure")
    todo = FILES + [SCHED]
    for f in todo:
        t = f.read_text()
        if "/p/" in f"/{f}/" or str(f).startswith("p/"):
            for k, v in PREVIEW.items(): t = t.replace(k, v)
        t = MARKER.sub("", t)
        full, short = fmt(a.amount)
        t = t.replace("[CREDIT_DOLLARS_SHORT]", short).replace("[CREDIT_DOLLARS_NUM]", str(a.amount)).replace("[CREDIT_DOLLARS_DEF]", a.definition.strip()).replace("[CREDIT_DOLLARS]", full)
        f.write_text(t)
    bad = [str(f) for f in todo if "[CREDIT_DOLLARS" in (s := f.read_text()) or "CREDIT_DOLLARS_PENDING" in s or "[pending]" in s or "[amount pending]" in s]
    for f in DIRS:
        h = (f / "index.html").read_text(); json.loads(json.dumps(re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S)))
        for blk in re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S): json.loads(blk)
        d = re.search(r'<meta name="description" content="([^"]+)"', h).group(1); ti = re.search(r"<title>(.*?)</title>", h).group(1)
        print(f"{f}: title {len(ti)} chars, meta {len(d)} chars")
    if bad: sys.exit("tokens or markers left in: " + ", ".join(bad))
    svg_og_to_png()
    print("filled. Next: open the -og.png (decode the .b64) and confirm the dollar figure fits on its line, /tmp/ocrenv/bin/python scripts/ocr_images.py, 10/10 review, python3 scripts/check_seo.py, push.")

if __name__ == "__main__": main()
