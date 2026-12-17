#!/usr/bin/env python3
"""Builds the plain LSA Command OG share card (1200x630 navy card, gold bar, footer claim) used by the *-og.svg files,
with the footer claim read from scripts/site_claims.json (key og_footer). Run from the repo root.

  python3 scripts/og_card.py --spec card.json --out /tmp/x-og.png      render one card (SVG + PNG) from a spec
  python3 scripts/og_card.py --sync                                    dry run: list *-og.svg files whose footer differs from the setting
  python3 scripts/og_card.py --sync --write                            rewrite those footers in place

Spec JSON: {"label": "LSA Command", "lines": ["Headline line 1", "line 2"], "sub": "Subtitle"}  (1 to 3 headline lines)
PNG rendering uses Pillow with the Inter font (headless Chrome hung on the box, Dec 17, 2026). A .svg --out writes only the SVG."""
import argparse, html, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from site_claims import claim

FONT = "Inter, Arial, Helvetica, sans-serif"
FOOTER_RE = re.compile(r'(<text[^>]*>)(Built for agencies\.[^<]*)(</text>)')

def card_svg(spec):
    e = lambda s: html.escape(s, quote=False)
    lines = spec["lines"][:3]
    t = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630"><rect width="1200" height="630" fill="#07243A"/>'
         f'<rect x="0" y="616" width="1200" height="14" fill="#F2A900"/>'
         f'<text x="80" y="110" font-family="{FONT}" font-size="30" font-weight="700" fill="#00AFC6">{e(spec.get("label", "LSA Command"))}</text>']
    for i, ln in enumerate(lines):
        t.append(f'<text x="80" y="{210 + 76 * i}" font-family="{FONT}" font-size="62" font-weight="800" fill="#ffffff">{e(ln)}</text>')
    if spec.get("sub"):
        t.append(f'<text x="80" y="478" font-family="{FONT}" font-size="30" font-weight="600" fill="#BFEFF5">{e(spec["sub"])}</text>')
    t.append(f'<text x="80" y="580" font-family="{FONT}" font-size="24" font-weight="600" fill="#ffffff">{e(claim("og_footer"))}</text></svg>')
    return "".join(t)

INTER = "/usr/share/fonts/truetype/sand-box/google/Inter/Inter-VariableFont_opsz,wght.ttf"

def _font(size, weight):
    from PIL import ImageFont
    try:
        f = ImageFont.truetype(INTER, size)
        try: f.set_variation_by_axes([min(32, max(14, size)), weight])
        except Exception: pass
        return f
    except OSError:
        return ImageFont.truetype("DejaVuSans-Bold.ttf" if weight >= 700 else "DejaVuSans.ttf", size)

def render_png(svg_text, out):
    """Draws the same card as card_svg() with Pillow (SVG text y = baseline). No browser needed."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1200, 630), "#07243A"); d = ImageDraw.Draw(im)
    d.rectangle([0, 616, 1200, 630], fill="#F2A900")
    for m in re.finditer(r'<text x="(\d+)" y="(\d+)"[^>]*font-size="(\d+)" font-weight="(\d+)" fill="([^"]+)">([^<]*)</text>', svg_text):
        x, y, size, wt, fill, txt = int(m[1]), int(m[2]), int(m[3]), int(m[4]), m[5], html.unescape(m[6])
        d.text((x, y), txt, font=_font(size, wt), fill=fill, anchor="ls")
    im.save(out, optimize=True)

def sync(write):
    want = claim("og_footer"); n = 0
    for p in sorted(Path(".").rglob("*-og.svg")):
        if ".git" in p.parts or "node_modules" in p.parts: continue
        t = p.read_text(); m = FOOTER_RE.search(t)
        if not m or m.group(2) == html.escape(want, quote=False): continue
        n += 1; print(f"{'WRITE' if write else 'WOULD WRITE'} {p}: {m.group(2)!r} -> {want!r}")
        if write: p.write_text(FOOTER_RE.sub(lambda mm: mm.group(1) + html.escape(want, quote=False) + mm.group(3), t, count=1))
    print(f"og_card --sync: {n} file(s) {'rewritten' if write else 'differ'}; footer setting = {want!r}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--spec"); ap.add_argument("--out"); ap.add_argument("--sync", action="store_true"); ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    if a.sync: sync(a.write); sys.exit(0)
    if not (a.spec and a.out): ap.error("--spec and --out are required unless --sync")
    svg = card_svg(json.loads(Path(a.spec).read_text()))
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".svg").write_text(svg)
    if out.suffix.lower() == ".png": render_png(svg, out)
    print(f"og_card: wrote {out.with_suffix('.svg')}" + (f" and {out}" if out.suffix.lower() == ".png" else ""))
