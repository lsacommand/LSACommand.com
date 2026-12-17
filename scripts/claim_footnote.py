#!/usr/bin/env python3
"""Adds, updates or removes the small-print footnote that explains the starred calls-answered proof line.
Every served page whose visible text shows the 97.7% proof line (claim("proof") in scripts/site_claims.json) gets claim("footnote")
once, in small print, just before </main> (else before the site <footer>, else before </body>), between
<!-- CLAIM-FOOTNOTE START --> / <!-- CLAIM-FOOTNOTE END --> markers so a re-run replaces it. /blog/ always carries it because
scheduled publishing adds post cards there. Run from the repo root:
  python3 scripts/claim_footnote.py           apply
  python3 scripts/claim_footnote.py --check   report only, exit 1 if any page is off
Why (Dec 17, 2026, Ryan): "97.7% of calls answered within 30 seconds when AI answers first*" must always have its asterisk explained
on the same page. check_seo.py fails any page that shows the proof line without this footnote."""
import html, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from site_claims import claim

ROOT = Path.cwd()
BLOCK = re.compile(r"[ \t]*<!-- CLAIM-FOOTNOTE START -->.*?<!-- CLAIM-FOOTNOTE END -->\n?", re.S)
ALWAYS = {"blog/index.html"}

def proof_number():
    m = re.match(r"\s*([\d.]+%)", claim("proof")); return m.group(1) if m else claim("proof")[:6]

def visible_text(t):
    t = re.sub(r"(?is)<head\b.*?</head>|<script\b.*?<\/script>|<style\b.*?</style>|<!--.*?-->", " ", t)
    return html.unescape(re.sub(r"<[^>]+>", " ", t))

def block():
    return ('<!-- CLAIM-FOOTNOTE START --><p data-claim-footnote style="font-size:0.78rem;line-height:1.5;color:#5b6b75;'
            'max-width:1100px;margin:28px auto 8px;padding:0 20px">' + html.escape(claim("footnote"), quote=False) + "</p><!-- CLAIM-FOOTNOTE END -->\n")

def needs(rel, t): return rel in ALWAYS or proof_number() in visible_text(BLOCK.sub("", t))

def fix(t, want):
    t2 = BLOCK.sub("", t)
    if not want: return t2
    low = t2.lower(); i = low.rfind("</main>")
    if i < 0: i = low.find("<footer")
    if i < 0: i = low.rfind("</body>")
    if i < 0: return t2
    ls = t2.rfind("\n", 0, i) + 1
    pre = t2[ls:i]
    if pre.strip() == "": return t2[:ls] + block() + t2[ls:]
    return t2[:i] + "\n" + block() + t2[i:]

def pages():
    for p in sorted(ROOT.rglob("*.html")):
        if {".git", "node_modules"} & set(p.parts): continue
        yield p.relative_to(ROOT).as_posix(), p

if __name__ == "__main__":
    check = "--check" in sys.argv; off = 0; n = 0
    for rel, p in pages():
        t = p.read_text(errors="replace"); new = fix(t, needs(rel, t))
        if new != t:
            off += 1
            if check: print(f"claim_footnote: {rel} needs the footnote updated")
            else: p.write_text(new)
        n += needs(rel, new)
    print(f"claim_footnote: {n} pages carry the footnote; {off} {'off' if check else 'updated'}")
    sys.exit(1 if (check and off) else 0)
