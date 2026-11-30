#!/usr/bin/env python3
"""Keep every live post discoverable by Google. Run from the repo root (the scheduled publisher runs it after each publish).
1. Adds a "More LSA guides" block (between AUTO-RELATED markers) to every live post and to /local-service-ads/,
   linking 4 to 5 related live posts, and makes sure every post gets at least MIN_INBOUND of these links.
2. Rewrites the "Latest guides" row (between AUTO-LATEST markers) in the homepage footer: the 6 newest posts
   from blog/index.html plus the /local-service-ads/ guide. The homepage is the page Google crawls most.
3. Adds any live page missing from sitemap.xml and sets <lastmod> to today (ET) for every page this run changed.
Titles and order come from the cards in blog/index.html (newest first). Idempotent: a second run changes nothing.
Usage: python3 scripts/seo_links.py [YYYY-MM-DD]   (date override for tests)"""
import html, re, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path.cwd(); SITE = "https://lsacommand.com"
TODAY = sys.argv[1] if len(sys.argv) > 1 else datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
PER_POST, MAX_PER_POST, MIN_INBOUND, LATEST = 4, 5, 3, 6
STOP = set("a an and the for to of in on with how what why your you is are it its do does or vs can after before now that this from "
           "google local service services ads ad lsa guide agencies agency 2026 which should get lead leads client clients every "
           "here when where who will our their them they need want more most into than also just".split())
R_START, R_END = "<!-- AUTO-RELATED START (scripts/seo_links.py) -->", "<!-- AUTO-RELATED END -->"
L_START, L_END = "<!-- AUTO-LATEST START (scripts/seo_links.py) -->", "<!-- AUTO-LATEST END -->"

def cards():
    t = (ROOT/"blog/index.html").read_text()
    out = []
    for m in re.finditer(r'<article class="post-card" data-cat="([^"]+)">.*?<h3><a href="/blog/([^/"]+)/">(.*?)</a></h3>', t, re.S):
        cat, slug, title = m.groups()
        if (ROOT/"blog"/slug/"index.html").exists(): out.append({"slug": slug, "cat": cat, "title": re.sub(r"<[^>]+>", "", title)})
    m = re.search(r'<article class="featured-post">.*?<p class="tag">Featured · ([^<]+)</p>\s*<h2><a href="/blog/([^/"]+)/">(.*?)</a></h2>', t, re.S)
    if m and (ROOT/"blog"/m.group(2)/"index.html").exists() and m.group(2) not in {p["slug"] for p in out}:
        out.append({"slug": m.group(2), "cat": m.group(1).strip(), "title": re.sub(r"<[^>]+>", "", m.group(3))})
    for d in sorted((ROOT/"blog").glob("*/index.html")):                 # live post with no card: use its <h1>
        if d.parent.name not in {p["slug"] for p in out}:
            h = re.search(r"<h1[^>]*>(.*?)</h1>", d.read_text(), re.S)
            out.append({"slug": d.parent.name, "cat": "", "title": re.sub(r"<[^>]+>", "", h.group(1)).strip() if h else d.parent.name})
            print("NO BLOG CARD", d.parent.name)
    def when(p):
        m = re.search(r'href="/blog/%s/".*?<time datetime="([^"]+)"' % re.escape(p["slug"]), t, re.S)
        return m.group(1) if m else "0000"
    out.sort(key=when, reverse=True)                                     # newest first (stable)
    return out

def words(s): return {w for w in re.findall(r"[a-z]+", html.unescape(s).lower()) if w not in STOP and len(w) > 2}
def toks(p):
    """Title and slug words count double; the page's meta description adds context."""
    t = (ROOT/"blog"/p["slug"]/"index.html").read_text()
    d = re.search(r'<meta name="description" content="([^"]*)"', t)
    return words(p["slug"].replace("-", " ") + " " + p["title"]), words(d.group(1) if d else "")

def related(posts):
    T = {p["slug"]: toks(p) for p in posts}
    def score(a, b):
        (ta, da), (tb, db) = T[a["slug"]], T[b["slug"]]
        return len(ta & tb) * 3 + len((ta | da) & (tb | db)) + (1.5 if a["cat"] == b["cat"] else 0)
    rel = {}
    for a in posts:
        ranked = sorted((b for b in posts if b is not a), key=lambda b: (-score(a, b), posts.index(b)))
        rel[a["slug"]] = [b["slug"] for b in ranked[:PER_POST]]
    inbound = {p["slug"]: 0 for p in posts}
    for lst in rel.values():
        for s in lst: inbound[s] += 1
    by = {p["slug"]: p for p in posts}
    for p in sorted(posts, key=lambda p: inbound[p["slug"]]):          # lift under-linked posts
        need = MIN_INBOUND - inbound[p["slug"]]
        if need <= 0: continue
        for a in sorted((a for a in posts if a is not p and p["slug"] not in rel[a["slug"]] and len(rel[a["slug"]]) < MAX_PER_POST),
                        key=lambda a: (-score(a, p), posts.index(a)))[:need]:
            rel[a["slug"]].append(p["slug"]); inbound[p["slug"]] += 1
    return rel, by

def block(slugs, by):
    li = "".join(f'<li><a href="/blog/{s}/">{by[s]["title"]}</a></li>' for s in slugs)
    return (f'{R_START}\n          <aside class="related" aria-label="More LSA guides"><p class="eyebrow">More LSA guides</p>'
            f'<ul>{li}</ul><p><a href="/blog/">All Google LSA guides</a></p></aside>\n          {R_END}')

def put_related(f, blk):
    t = f.read_text()
    if R_START in t:
        new = re.sub(re.escape(R_START) + r".*?" + re.escape(R_END), lambda m: blk, t, flags=re.S)
    else:
        ms = list(re.finditer(r"\n(\s*)</div>\s*</div>\s*</article>", t))
        if not ms: print("NO INSERT POINT", f); return False
        i = ms[-1].start(); new = t[:i] + "\n          " + blk + t[i:]
    if new != t: f.write_text(new); return True
    return False

def put_latest(posts, by):
    f = ROOT/"index.html"; t = f.read_text()
    links = "".join(f'\n                <a href="/blog/{p["slug"]}/" class="hover:text-teal hover:underline">{p["title"].split(":")[0]}</a>' for p in posts[:LATEST])
    blk = (f'{L_START}\n            <nav aria-label="Latest guides" class="flex flex-wrap justify-center gap-x-6 gap-y-2 mb-4">'
           f'\n                <a href="/local-service-ads/" class="hover:text-teal hover:underline">Local Service Ads guide</a>{links}'
           f'\n            </nav>\n            {L_END}')
    if L_START in t: new = re.sub(re.escape(L_START) + r".*?" + re.escape(L_END), lambda m: blk, t, flags=re.S)
    else:
        anchor = '<nav aria-label="Footer navigation"'
        if anchor not in t: print("NO HOMEPAGE ANCHOR"); return False
        new = t.replace(anchor, blk + "\n            " + anchor, 1)
    if new != t: f.write_text(new); return True
    return False

def url_of(f):
    rel = f.relative_to(ROOT).as_posix()
    return SITE + "/" + (rel[:-len("index.html")] if rel.endswith("index.html") else rel)

def sitemap(changed_urls, posts):
    sm = ROOT/"sitemap.xml"; t = sm.read_text()
    for p in posts:
        u = f"{SITE}/blog/{p['slug']}/"
        if f"<loc>{u}</loc>" not in t:
            t = t.replace("</urlset>", f"  <url><loc>{u}</loc><lastmod>{TODAY}</lastmod></url>\n</urlset>"); print("sitemap add", u)
    for u in changed_urls:
        t = re.sub(rf"(<loc>{re.escape(u)}</loc><lastmod>)[^<]*(</lastmod>)", rf"\g<1>{TODAY}\g<2>", t)
    if t != sm.read_text(): sm.write_text(t)

if __name__ == "__main__":
    posts = cards()
    rel, by = related(posts)
    changed = []
    for p in posts:
        f = ROOT/"blog"/p["slug"]/"index.html"
        if put_related(f, block(rel[p["slug"]], by)): changed.append(url_of(f))
    hub = ROOT/"local-service-ads/index.html"
    if hub.exists():
        hub_slugs = [p["slug"] for p in posts if p["cat"] != "Agency guides"][:3] + [p["slug"] for p in posts if p["cat"] == "Agency guides"][:2]
        if put_related(hub, block(hub_slugs, by)): changed.append(url_of(hub))
    if put_latest(posts, by): changed.append(SITE + "/")
    sitemap(changed, posts)
    print(f"seo_links: {len(posts)} posts, {len(changed)} pages changed, lastmod {TODAY}")
