#!/usr/bin/env python3
"""Indexing guardrail. Exits 1 (fails the GitHub run, which emails the repo owner) if any live post could be missed by Google.
Repo checks (default):  every blog/<slug>/ is in sitemap.xml, has a card on /blog/, has the AUTO-RELATED block,
  gets >= 3 internal links from other pages, has a self canonical and no noindex; every sitemap URL exists;
  robots.txt allows crawling and lists the sitemap; vercel.json sets no X-Robots-Tag; the homepage footer lists the newest post.
Live checks (--live [slug ...]): the same facts on https://lsacommand.com after deploy, retried for up to 10 minutes.
  With no slugs it checks the newest post on /blog/. Usage: python3 scripts/check_seo.py [--live [slug ...]]"""
import json, re, sys, time, urllib.request
from pathlib import Path
ROOT = Path.cwd(); SITE = "https://lsacommand.com"; errs = []
def err(m): errs.append(m); print("FAIL", m)
def links(html): return set(re.findall(r'<a\s[^>]*href="(?:https://lsacommand\.com)?(/[^"#?]*)', html))

def repo():
    sm = (ROOT/"sitemap.xml").read_text(); locs = re.findall(r"<loc>([^<]+)</loc>", sm)
    blog = (ROOT/"blog/index.html").read_text(); home = (ROOT/"index.html").read_text()
    pages = {p: p.read_text() for p in ROOT.rglob("*.html") if not ({".git", "_scheduled", "node_modules"} & set(p.parts))}
    inbound = {}
    for p, t in pages.items():
        for l in links(t): inbound.setdefault(l, set()).add(p)
    posts = sorted(d.parent.name for d in (ROOT/"blog").glob("*/index.html"))
    for s in posts:
        u = f"/blog/{s}/"; t = pages[ROOT/"blog"/s/"index.html"]
        if f"<loc>{SITE}{u}</loc>" not in sm: err(f"{u} missing from sitemap.xml")
        if f'href="{u}"' not in blog: err(f"{u} has no link on /blog/")
        if "AUTO-RELATED START" not in t: err(f"{u} has no AUTO-RELATED block (run scripts/seo_links.py)")
        n = len({p for p in inbound.get(u, set()) if p != ROOT/"blog"/s/"index.html"})
        if n < 3: err(f"{u} has only {n} internal links pointing to it (need 3+)")
        c = re.search(r'<link rel="canonical" href="([^"]+)"', t)
        if not c or c.group(1) != SITE + u: err(f"{u} canonical is {c.group(1) if c else 'missing'}")
        if re.search(r'<meta[^>]+name="robots"[^>]+noindex', t, re.I): err(f"{u} has noindex")
        if "VIDEO_ID_PENDING" in t: err(f"{u} is live with VIDEO_ID_PENDING")
    for l in locs:
        rel = l.replace(SITE + "/", "")
        f = ROOT/(rel + "index.html" if rel == "" or rel.endswith("/") else rel)
        if not f.exists(): err(f"sitemap lists {l} but {f.relative_to(ROOT)} does not exist")
    if len(set(locs)) != len(locs): err("sitemap.xml has duplicate URLs")
    rb = (ROOT/"robots.txt").read_text()
    if f"Sitemap: {SITE}/sitemap.xml" not in rb: err("robots.txt has no Sitemap line")
    if re.search(r"(?im)^Disallow:\s*/\s*$", rb): err("robots.txt disallows the whole site")
    if "x-robots-tag" in (ROOT/"vercel.json").read_text().lower(): err("vercel.json sets an X-Robots-Tag header")
    newest = re.search(r'<section class="post-grid"[^>]*>\s*<article class="post-card"[^>]*>.*?href="(/blog/[^"]+)"', blog, re.S)
    m = re.search(r"AUTO-LATEST START.*?AUTO-LATEST END", home, re.S)
    if not m: err("homepage has no AUTO-LATEST block")
    elif newest and newest.group(1) not in m.group(0): err(f"homepage latest guides do not include {newest.group(1)}")
    print(f"check_seo repo: {len(posts)} posts, {len(locs)} sitemap URLs, {len(errs)} problems")

def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; LSACommandSEOCheck/1.0)"}), timeout=30)
    return r.status, dict((k.lower(), v) for k, v in r.headers.items()), r.read().decode("utf-8", "replace")

def live(slugs):
    if not slugs:
        _, _, b = get(SITE + "/blog/")
        m = re.search(r'<section class="post-grid"[^>]*>\s*<article class="post-card"[^>]*>.*?href="/blog/([^/"]+)/"', b, re.S)
        slugs = [m.group(1)] if m else []
    for attempt in range(10):
        errs.clear()
        try:
            _, _, sm = get(SITE + "/sitemap.xml"); _, _, blog = get(SITE + "/blog/"); _, _, home = get(SITE + "/")
            for s in slugs:
                u = f"/blog/{s}/"
                st, h, t = get(SITE + u)
                if st != 200: err(f"{u} returned {st}")
                if "noindex" in h.get("x-robots-tag", ""): err(f"{u} sends X-Robots-Tag noindex")
                if f"<loc>{SITE}{u}</loc>" not in sm: err(f"{u} not in live sitemap")
                if f'href="{u}"' not in blog: err(f"{u} not linked from live /blog/")
                if f'href="{u}"' not in home: err(f"{u} not linked from live homepage")
                if re.search(r'<meta[^>]+name="robots"[^>]+noindex', t, re.I): err(f"{u} live page has noindex")
        except Exception as e: err(f"fetch failed: {e}")
        if not errs: break
        print(f"live check attempt {attempt + 1} failed, retrying in 60s"); time.sleep(60)
    print(f"check_seo live: {slugs}, {len(errs)} problems")

if __name__ == "__main__":
    if "--live" in sys.argv: live([a for a in sys.argv[sys.argv.index("--live") + 1:]])
    else: repo()
    sys.exit(1 if errs else 0)
