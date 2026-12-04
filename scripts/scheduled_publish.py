#!/usr/bin/env python3
"""Publish scheduled posts. Run from the repo root (every 15 minutes by .github/workflows/scheduled-publish.yml).
_scheduled/schedule.json lists posts: {"publish_at": ISO time with offset, "from": "_scheduled/<slug>", "to": "blog/<slug>",
"sitemap": "/blog/<slug>/", "card": "<article class=post-card ...>...</article>" (optional blog index card)}.
A due post is moved into place, added to sitemap.xml and blog/index.html (and /blog/ lastmod bumped), and removed from the schedule.
The workflow then runs scripts/seo_links.py (related links, homepage latest guides, lastmod) and scripts/check_seo.py (fails the run on any gap).
A post that still contains VIDEO_ID_PENDING is HELD (not published) and reported. Any <file>.b64 in a post folder is decoded to <file> on publish.
Also removes <!-- BLACK-FRIDAY-OFFER-START ... END --> blocks once the offer has ended (Dec 16, 2026 00:00 ET).
When a post in _scheduled/share-previews.json publishes, its /p/<token>/<slug>/ copy is removed and a 301 to the live URL is added to vercel.json.
MANUAL STEP when the credit approval rate study publishes (/blog/google-local-services-ads-credit-approval-rate/): repoint the dispute redirects in
vercel.json (/blog/how-to-dispute-google-lsa-leads/, /blog/lsa-lead-disputes-agencies/, /tools/lsa-lead-dispute-helper/, with and without index.html)
to the study URL, in the same commit. See _scheduled/DISPUTE-REDIRECTS-README.md."""
import json, re, shutil, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path.cwd(); SCHED = ROOT/"_scheduled/schedule.json"
NOW = datetime.now(ZoneInfo("America/New_York"))
if len(sys.argv) > 1: NOW = datetime.fromisoformat(sys.argv[1])  # test override
BF_END = datetime(2026, 12, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
changed = []
items = json.loads(SCHED.read_text()) if SCHED.exists() else []
keep = []
for it in items:
    due = datetime.fromisoformat(it["publish_at"])
    src, dst = ROOT/it["from"], ROOT/it["to"]
    if due > NOW: keep.append(it); continue
    if not src.exists(): print("MISSING", it["from"]); keep.append(it); continue
    if "VIDEO_ID_PENDING" in (src/"index.html").read_text():
        print("HELD (VIDEO_ID_PENDING)", it["from"]); keep.append(it); continue
    if dst.exists(): shutil.rmtree(dst)
    shutil.move(str(src), str(dst)); changed.append(it["to"])
    # Binary images can be committed as base64 text (<name>.webp.b64) when only a text-only Git API is available.
    # Decode them into real files on publish so the live post serves real images.
    import base64
    for b in list(dst.rglob("*.b64")):
        b.with_suffix("").write_bytes(base64.b64decode(b.read_text())); b.unlink()
    sm = ROOT/"sitemap.xml"
    if sm.exists() and it["sitemap"] not in sm.read_text():
        d = NOW.strftime("%Y-%m-%d")
        sm.write_text(sm.read_text().replace("</urlset>", f'  <url><loc>https://lsacommand.com{it["sitemap"]}</loc><lastmod>{d}</lastmod></url>\n</urlset>'))
    bi = ROOT/"blog/index.html"
    if it.get("card") and bi.exists() and it["sitemap"] not in bi.read_text():
        anchor = '<section class="post-grid" aria-label="All guides">\n'
        t = bi.read_text()
        if anchor in t:
            bi.write_text(t.replace(anchor, anchor + it["card"] + "\n", 1))
            if sm.exists():  # /blog/ changed today, so its sitemap lastmod must say so
                sm.write_text(re.sub(r"(<loc>https://lsacommand.com/blog/</loc><lastmod>)[^<]*", r"\g<1>" + NOW.strftime("%Y-%m-%d"), sm.read_text()))
        else: print("BLOG INDEX ANCHOR MISSING, card not added", it["to"])
SCHED.parent.mkdir(exist_ok=True); SCHED.write_text(json.dumps(keep, indent=2) + "\n")
if NOW >= BF_END:
    pat = re.compile(r"[ \t]*<!-- BLACK-FRIDAY-OFFER[- ]START.*?BLACK-FRIDAY-OFFER[- ]END -->\n?"
                     r"|[ \t]*<!-- BLACK-FRIDAY contents link:[^>]*-->\n[ \t]*<li>.*?</li>\n?", re.S)
    for f in ROOT.glob("**/*.html"):
        if ".git" in f.parts: continue
        t = f.read_text()
        if "BLACK-FRIDAY" in t and pat.search(t): f.write_text(pat.sub("", t)); changed.append(str(f.relative_to(ROOT)))

# Retire shareable /p/<token>/<slug>/ previews once the matching post is live.
# Mapping lives in _scheduled/ so it is not deployed (see .vercelignore).
PREVIEW_MAP = ROOT/"_scheduled"/"share-previews.json"
if changed and PREVIEW_MAP.exists():
    published = {Path(c).name for c in changed if isinstance(c, str) and str(c).startswith("blog/")}
    previews = json.loads(PREVIEW_MAP.read_text())
    remain = []
    vj_path = ROOT/"vercel.json"
    vj = json.loads(vj_path.read_text()) if vj_path.exists() else {}
    redirects = vj.setdefault("redirects", [])
    vj_changed = False
    for pr in previews:
        if pr.get("slug") not in published:
            remain.append(pr)
            continue
        dest_dir = ROOT/"p"/pr["token"]/pr["slug"]
        if dest_dir.exists():
            shutil.rmtree(dest_dir)
        parent = dest_dir.parent
        if parent.exists() and parent != ROOT/"p" and not any(parent.iterdir()):
            parent.rmdir()
        live = pr.get("live") or f"/blog/{pr['slug']}/"
        src = pr.get("path") or f"/p/{pr['token']}/{pr['slug']}/"
        sources = [src, src.rstrip("/")]
        for source in sources:
            if not any(r.get("source") == source for r in redirects):
                redirects.insert(1, {"source": source, "destination": live, "permanent": True})
                vj_changed = True
        print("PREVIEW RETIRED", src, "->", live)
        changed.append(f"preview:{pr['slug']}")
    PREVIEW_MAP.write_text(json.dumps(remain, indent=2) + "\n")
    if vj_changed:
        vj_path.write_text(json.dumps(vj, indent=2) + "\n")

print("changed:", changed if changed else "nothing due")
