#!/usr/bin/env python3
"""Publish scheduled posts. Run from the repo root (every 15 minutes by .github/workflows/scheduled-publish.yml).
_scheduled/schedule.json lists posts: {"publish_at": ISO time with offset, "from": "_scheduled/<slug>", "to": "blog/<slug>",
"sitemap": "/blog/<slug>/", "card": "<article class=post-card ...>...</article>" (optional blog index card)}.
A due post is moved into place, added to sitemap.xml and blog/index.html (and /blog/ lastmod bumped), and removed from the schedule.
The workflow then runs scripts/seo_links.py (related links, homepage latest guides, lastmod) and scripts/check_seo.py (fails the run on any gap).
A post that still contains a hold marker (VIDEO_ID_PENDING, CREDIT_DOLLARS_PENDING, or an unfilled [CREDIT_DOLLARS...], [CREDIT_CPL_...] or [CREDIT_PERBIZ_...] token, or CREDIT_CPL_PENDING or CAP_SPLIT_PENDING) is HELD (not published) and reported.
A post that links to another /blog/<slug>/ still waiting in the schedule is HELD too, so a publish never ships a link to a page that is not out yet.
Optional per-post keys, applied in the same run the post publishes: "patches" [{"file", "find", "replace"}] edits live pages
(if any "find" text is missing the post is HELD and reported, so a live page never gets half an update); "remove_dirs" [repo paths]
deletes retired /p/ preview folders; "redirects" [{"source", "destination"}] adds 301s or repoints existing ones in vercel.json. Any <file>.b64 in a post folder is decoded to <file> on publish.
Also removes <!-- BLACK-FRIDAY-OFFER-START ... END --> blocks once the year-end agency offer is over (backstop from Dec 17, 2026 6:30 AM ET).
When a post in _scheduled/share-previews.json publishes, its /p/<token>/<slug>/ copy is removed and a 301 to the live URL is added to vercel.json.
When the credit approval rate study publishes, its schedule entry repoints the dispute redirects in vercel.json to the study URL
("redirects" key), so the old manual step is automated. See _scheduled/DISPUTE-REDIRECTS-README.md."""
import json, re, shutil, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path.cwd(); SCHED = ROOT/"_scheduled/schedule.json"
NOW = datetime.now(ZoneInfo("America/New_York"))
if len(sys.argv) > 1: NOW = datetime.fromisoformat(sys.argv[1])  # test override
# Dec 9, 2026: the year-end agency offer comes off by the removal patch at 6:00 AM ET on Dec 17; this is the backstop.
BF_END = datetime(2026, 12, 17, 6, 30, tzinfo=ZoneInfo("America/New_York"))
HOLD_MARKERS = ("VIDEO_ID_PENDING", "CREDIT_DOLLARS_PENDING", "[CREDIT_DOLLARS", "CREDIT_CPL_PENDING", "[CREDIT_CPL_", "[CREDIT_PERBIZ_", "CAP_SPLIT_PENDING")  # "[CREDIT_DOLLARS" catches every unfilled dollar token
changed = []
items = json.loads(SCHED.read_text()) if SCHED.exists() else []
keep = []
waiting = {Path(i["to"]).name for i in items}  # slugs not published yet; a post that links to one of these is held
vj_extra = []  # (source, destination) 301s requested by posts published this run
for it in items:
    due = datetime.fromisoformat(it["publish_at"])
    src, dst = ROOT/it["from"], ROOT/it["to"]
    if due > NOW: keep.append(it); continue
    # Dec 9, 2026: a "hold" key now holds the post by itself. Before this, only a hold marker in the HTML held a post,
    # so a post with a hold key but no marker (electrician, Jan 21) would still have published without its video.
    if it.get("hold"): print("HELD (hold key)", it["from"]); keep.append(it); continue
    if not src.exists(): print("MISSING", it["from"]); keep.append(it); continue
    html = (src/"index.html").read_text()
    marker = next((m for m in HOLD_MARKERS if m in html), None)
    if marker:
        print(f"HELD ({marker})", it["from"]); keep.append(it); continue
    deps = sorted({m for m in re.findall(r'href="(?:https://lsacommand\.com)?/blog/([^/"#?]+)/', html) if m in waiting and m != Path(it["to"]).name})
    if deps:
        print("HELD (links to unpublished " + ", ".join(deps) + ")", it["from"]); keep.append(it); continue
    # Dec 15, 2026: a patch with an "optional" key (a reason) is applied only when its file and text exist; it never holds a post.
    patch_ok = lambda p: (ROOT/p["file"]).exists() and p["find"] in (ROOT/p["file"]).read_text()
    misses = [p["file"] for p in it.get("patches", []) if not p.get("optional") and not patch_ok(p)]
    if misses:
        print("HELD (PATCH MISS: live text changed in " + ", ".join(misses) + "; refresh the patch)", it["from"]); keep.append(it); continue
    for p in it.get("patches", []):
        if p.get("optional") and not patch_ok(p): print("OPTIONAL PATCH SKIPPED", p["file"]); continue
        f = ROOT/p["file"]; f.write_text(f.read_text().replace(p["find"], p["replace"], 1)); changed.append(p["file"])
    for d in it.get("remove_dirs", []):
        if (ROOT/d).exists(): shutil.rmtree(ROOT/d); changed.append(d)
    vj_extra += [(r["source"], r["destination"]) for r in it.get("redirects", [])]
    waiting.discard(Path(it["to"]).name)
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

if vj_extra:
    vjp = ROOT/"vercel.json"; vjd = json.loads(vjp.read_text()); reds = vjd.setdefault("redirects", [])
    for source, dest in vj_extra:
        hit = [r for r in reds if r.get("source") == source and "has" not in r]
        for r in hit: r["destination"] = dest
        if not hit: reds.insert(1, {"source": source, "destination": dest, "permanent": True})
        print("REDIRECT", source, "->", dest)
    vjp.write_text(json.dumps(vjd, indent=2) + "\n")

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
