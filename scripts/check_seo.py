#!/usr/bin/env python3
"""Indexing guardrail. Exits 1 (fails the GitHub run, which emails the repo owner) if any live post could be missed by Google.
Repo checks (default):  every blog/<slug>/ is in sitemap.xml, has a card on /blog/, has the AUTO-RELATED block,
  gets >= 3 internal links from other pages, has a self canonical and no noindex; every sitemap URL exists;
  robots.txt allows crawling and lists the sitemap; vercel.json may set X-Robots-Tag only on the noindex SOP PDF under /guides/negative-keywords/ and on /p/:path* shareable preview copies; the homepage footer lists the newest post;
  every JSON-LD block parses and VideoObject/Article fields and dates pass (see structured_data).
Live checks (--live [slug ...]): the same facts on https://lsacommand.com after deploy, retried for up to 10 minutes.
  With no slugs it checks the newest post on /blog/. Usage: python3 scripts/check_seo.py [--publish] [--offline] [--selftest] [--live [slug ...]]
  --offline skips the YouTube publish date lookups (VideoObject uploadDate before the YouTube publish date only WARNs)."""
import html, json, re, sys, time, urllib.request
from pathlib import Path
ROOT = Path.cwd(); SITE = "https://lsacommand.com"; errs = []
def err(m): errs.append(m); print("FAIL", m)
def links(html): return set(re.findall(r'<a\s[^>]*href="(?:https://lsacommand\.com)?(/[^"#?]*)', html))

def repo():
    sm = (ROOT/"sitemap.xml").read_text(); locs = re.findall(r"<loc>([^<]+)</loc>", sm)
    blog = (ROOT/"blog/index.html").read_text(); home = (ROOT/"index.html").read_text()
    pages = {p: p.read_text() for p in ROOT.rglob("*.html") if not ({".git", "_scheduled", "node_modules"} & set(p.parts)) and "p" not in p.parts}
    inbound = {}
    for p, t in pages.items():
        for l in links(t): inbound.setdefault(l, set()).add(p)
    # Retired dispute-help posts are 301-redirected (vercel.json) to live pages that do not imply dispute work
    # (Ryan, Dec 3, 2026, 5:44 PM), so they are out of the sitemap, need no /blog/ card and no inbound internal links.
    DELINKED = {"how-to-dispute-google-lsa-leads", "lsa-lead-disputes-agencies"}
    redirects_now = [r["source"] for r in json.loads((ROOT/"vercel.json").read_text()).get("redirects", []) if "has" not in r]
    posts = sorted(d.parent.name for d in (ROOT/"blog").glob("*/index.html"))
    for s in posts:
        u = f"/blog/{s}/"; t = pages[ROOT/"blog"/s/"index.html"]
        if f"<loc>{SITE}{u}</loc>" not in sm and not (s in DELINKED and u in redirects_now): err(f"{u} missing from sitemap.xml")
        if s in DELINKED and u in redirects_now and f"<loc>{SITE}{u}</loc>" in sm: err(f"{u} is redirected but still in sitemap.xml")
        if s not in DELINKED and f'href="{u}"' not in blog: err(f"{u} has no link on /blog/")
        if "AUTO-RELATED START" not in t: err(f"{u} has no AUTO-RELATED block (run scripts/seo_links.py)")
        n = len({p for p in inbound.get(u, set()) if p != ROOT/"blog"/s/"index.html"})
        if s not in DELINKED and n < 3: err(f"{u} has only {n} internal links pointing to it (need 3+)")
        c = re.search(r'<link rel="canonical" href="([^"]+)"', t)
        if not c or c.group(1) != SITE + u: err(f"{u} canonical is {c.group(1) if c else 'missing'}")
        if re.search(r'<meta[^>]+name="robots"[^>]+noindex', t, re.I): err(f"{u} has noindex")
        if "VIDEO_ID_PENDING" in t: err(f"{u} is live with VIDEO_ID_PENDING")
    for pg, t in pages.items():  # data placeholders must never reach a served page (the /p/ previews are excluded from pages)
        if any(m in t for m in ("CREDIT_DOLLARS_PENDING", "[CREDIT_DOLLARS", "[DOLLARS CREDITED BACK", "CREDIT_CPL_PENDING", "[CREDIT_CPL_", "[CREDIT_PERBIZ_", "CAP_SPLIT_PENDING")): err(f"{pg.relative_to(ROOT)} is live with a data hold marker or placeholder (CREDIT_DOLLARS_PENDING, CREDIT_CPL_PENDING, CAP_SPLIT_PENDING or a [CREDIT_...] token)")
    for l in locs:
        rel = l.replace(SITE + "/", "")
        f = ROOT/(rel + "index.html" if rel == "" or rel.endswith("/") else rel)
        if not f.exists(): err(f"sitemap lists {l} but {f.relative_to(ROOT)} does not exist")
    if len(set(locs)) != len(locs): err("sitemap.xml has duplicate URLs")
    # Every internal page link on a live page must resolve (catches links to unpublished, scheduled or removed pages).
    redirects = [r["source"] for r in json.loads((ROOT/"vercel.json").read_text()).get("redirects", []) if "has" not in r]
    def resolves(path):
        if any(path == r or (r.endswith("/:path*") and path.startswith(r[:-len(":path*")])) for r in redirects): return True
        f = ROOT/path.lstrip("/")
        return f.is_file() or (f/"index.html").is_file() or f.with_name(f.name + ".b64").is_file()
    for pg, t in pages.items():
        for l in links(t):
            if l.startswith("/") and not l.startswith("//") and not resolves(l.split("#")[0]):
                err(f"{pg.relative_to(ROOT)} links to {l}, which is not a live page (unpublished, removed or typo)")
    # Scheduled posts: each link must be live already or go to a post scheduled no later than this one,
    # so a publish never ships a link to a page that is not out yet.
    serr = (lambda m: print("WARN", m)) if "--publish" in sys.argv else err  # never block today's publish over a future post
    sp = ROOT/"_scheduled/schedule.json"
    if sp.exists():
        sched = json.loads(sp.read_text()); when = {i["to"].strip("/").split("/")[-1]: i["publish_at"] for i in sched}
        for i in sched:
            f = ROOT/i["from"]/"index.html"
            if not f.exists(): continue
            for l in links(f.read_text()):
                l = l.split("#")[0]
                if not l.startswith("/") or l.startswith("//") or resolves(l): continue
                m = re.match(r"/blog/([^/]+)/(.*)$", l)
                if m and m.group(1) in when:  # a scheduled post (itself or another): file must exist in its folder
                    src = next(x["from"] for x in sched if x["to"].strip("/").split("/")[-1] == m.group(1))
                    g = ROOT/src/m.group(2)  # images may sit as <name>.b64 until publish decodes them
                    if not (g.is_file() or g.with_name(g.name + ".b64").is_file() or (g/"index.html").is_file()): serr(f"{i['from']} links to {l}, which does not exist in {src}")
                    elif when[m.group(1)] > i["publish_at"]:
                        serr(f"{i['from']} ({i['publish_at'][:10]}) links to {l}, which publishes later ({when[m.group(1)][:10]})")
                else: serr(f"{i['from']} links to {l}, which is neither live nor scheduled")
    rb = (ROOT/"robots.txt").read_text()
    if f"Sitemap: {SITE}/sitemap.xml" not in rb: err("robots.txt has no Sitemap line")
    if re.search(r"(?im)^Disallow:\s*/\s*$", rb): err("robots.txt disallows the whole site")
    allowed_xrobots = {"/guides/negative-keywords/how-to-add-negative-keywords.pdf", "/p/(.*)"}
    for rule in json.loads((ROOT/"vercel.json").read_text()).get("headers") or []:
        keys = [h.get("key", "").lower() for h in rule.get("headers") or []]
        if any(k == "x-robots-tag" for k in keys) and rule.get("source") not in allowed_xrobots:
            err(f"vercel.json sets an X-Robots-Tag header on unexpected path {rule.get('source')}")
    newest = re.search(r'<section class="post-grid"[^>]*>\s*<article class="post-card"[^>]*>.*?href="(/blog/[^"]+)"', blog, re.S)
    m = re.search(r"AUTO-LATEST START.*?AUTO-LATEST END", home, re.S)
    if not m: err("homepage has no AUTO-LATEST block")
    elif newest and newest.group(1) not in m.group(0): err(f"homepage latest guides do not include {newest.group(1)}")
    print(f"check_seo repo: {len(posts)} posts, {len(locs)} sitemap URLs, {len(errs)} problems")

TZ_RE = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:\d\d)$")
ARTICLE_TYPES = {"Article", "BlogPosting", "NewsArticle", "TechArticle"}
def _nodes(o):
    if isinstance(o, dict):
        yield o
        for v in o.values(): yield from _nodes(v)
    elif isinstance(o, list):
        for v in o: yield from _nodes(v)
def _types(n):
    t = n.get("@type", []); return set(t if isinstance(t, list) else [t])

def parse_ld(rel, text, report):
    """Parse one JSON-LD block. A block that does not parse is reported through report() and returns None.
    Dec 11, 2026: the old inline handler bound the exception to the name of the reporter ("except Exception as e: e(...)"),
    so a broken block crashed the whole run with a TypeError instead of failing it with a message."""
    try: return json.loads(text)
    except Exception as ex:
        report(f"{rel}: JSON-LD does not parse ({ex})"); return None

def structured_data():
    """JSON-LD guardrail: every block parses; VideoObject has name, description, thumbnailUrl, uploadDate with
    timezone, and embedUrl or contentUrl; Article/BlogPosting has datePublished, and every date has a timezone.
    Checks live pages and _scheduled/ posts (so a post is fixed before it publishes)."""
    files = [p for p in ROOT.rglob("*.html") if not ({".git", "node_modules"} & set(p.parts)) and "p" not in p.parts]
    blocks = 0
    for f in sorted(files):
        rel = f.relative_to(ROOT).as_posix()
        # In the publish run (--publish), a future post's problem warns instead of blocking today's publish;
        # the push/PR check (no flag) still fails on it, and the post is checked again once it is live.
        e = (lambda m: print("WARN", m)) if ("--publish" in sys.argv and rel.startswith("_scheduled/")) else err
        for m in re.finditer(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", f.read_text(), re.S):
            blocks += 1
            data = parse_ld(rel, m.group(1), e)
            if data is None: continue
            roots = data if isinstance(data, list) else [data]
            top = {id(r) for r in roots} | {id(g) for r in roots if isinstance(r, dict) for g in r.get("@graph", []) if isinstance(g, dict)}
            for n in _nodes(data):  # top = page-level nodes; nested references (hasPart, itemListElement) only need valid dates
                ty = _types(n)
                for k in ("uploadDate", "datePublished", "dateModified"):
                    if k in n and not TZ_RE.match(str(n[k])): e(f"{rel}: {'/'.join(sorted(ty)) or 'node'} {k} '{n[k]}' needs full ISO 8601 with timezone")
                if "VideoObject" in ty:
                    for k in ("name", "description", "thumbnailUrl", "uploadDate"):
                        if not n.get(k): e(f"{rel}: VideoObject missing {k}")
                    if not (n.get("embedUrl") or n.get("contentUrl")): e(f"{rel}: VideoObject needs embedUrl or contentUrl")
                if ty & ARTICLE_TYPES and id(n) in top and not n.get("datePublished"): e(f"{rel}: {'/'.join(sorted(ty & ARTICLE_TYPES))} missing datePublished")
    print(f"check_seo structured data: {blocks} JSON-LD blocks in {len(files)} files")

# Retired claims and dispute-help links (Ryan, Dec 3, 2026). Weekly lead summary and 24/7 are APPROVED claims
# (Ryan, Dec 4, 2026, 11:42 AM ET) and must never be listed here. Scans every HTML, SVG, JS, JSON, TXT and XML file,
# including _scheduled/ posts and the /p/ shareable previews. The dispute pages themselves may still link to each other.
RETIRED_CLAIMS = [
    # Dec 16, 2026: the year-end agency offer ended and was removed sitewide. Edited posts re-introduced it as plain paragraphs (markers lost), so match the wording itself.
    (r"Year-end agency offer[:,.]|aria-label=\"Year-end agency offer|\b5 client locations live", "expired year-end agency offer"),
    # Dec 16, 2026: text scraped from the page chrome or editor notes must never land in a post body.
    (r"<p>Book my walkthrough\u00d7</p>|\(Insert <code>|exact alt text from Section|\((?:Keep|Insert|Add|Replace|Place) existing [^)]{0,80}\bhere\b|verified <code>alt</code> text from Edit", "scraped page text or editor note in a post"),
    (r"\brings?\s+(?:(?:your|their|the|its)\s+)?(?:(?:client|team|business)(?:'s|’s)\s+)?(?:(?:own\s+)?team|phones?)\s+first\b|\b(?:your|their|the|client(?:'s|’s)|business(?:'s|’s))\s+team\s+rings?\s+first\b|\bteam\s+rings?\s+first\b", "team rings first"),
    (r"(?<!from the )(?<!from )\bfirst\s+rings?\b(?!\s+to\b)|\bgets?\s+the\s+first\s+ring\b", "team gets the first ring"),
    (r"\b(?:10|ten)\s*(?:to|-|–)\s*(?:15|fifteen)\s*sec", "first 10 to 15 seconds"),
    (r"\bteam\s+first\b", "team first"),
    (r"\b(?:calls?|phones?|lines?)\s+rings?\s+(?:(?:the|your|their|its)\s+)?(?:client|business|office|firm|team|owner|staff|intake)(?:'s|’s)?\s*(?:(?:own\s+)?team\s+|phones?\s+)?first\b", "calls ring the client first"),
    (r"\brings?\s+(?:(?:the|your|their|its)\s+)?(?:client|business|office|firm|owner|staff|intake)(?:'s|’s)?\s+(?:own\s+)?team\b", "call rings the client's team"),
    (r"\bno\s+pickup,?\s+so\s+(?:the\s+)?AI\b", "no pickup so the AI answers"),
    (r"\bhumans?\s+first\b|\bhuman-first\b", "humans first"),
    (r"\bfirst\s+shot\b|\bgets\s+(?:its|their)\s+shot\b", "team gets first shot"),
    (r"\bfirst\s+chance\s+at\b", "first chance at the call"),
    (r"\bpeople\s+get\s+priority\b", "people get priority"),
    (r"\bbuilds?\s+the\s+reviews\b|\bmore\s+of\s+the\s+reviews\s+homeowners\s+compare\b", "builds the reviews"),
    # Added after the image-text miss (Dec 4, 2026): other ways of saying the team rings or answers first, and the retired
    # 10 to 15 / 15 second answer time. "30 seconds", "24/7" and "weekly lead summary" are approved and must never be listed here.
    (r"\brings?\s+first\b|\bfirst\s+to\s+ring\b", "rings first"),
    (r"\bteam\s+(?:answers?|picks?\s+up|takes\s+the\s+call|gets?)\s+first\b|\bteam\s+gets\s+the\s+first\b", "team answers first"),
    (r"\b(?:10|ten)\s*(?:to|or|-|–)\s*(?:15|fifteen)\s*s(?:ec|\b)", "10 to 15 seconds (any spelling)"),
    (r"(?<![:\d.])\b(?:15|fifteen)[\s-]*(?:seconds?|secs?)\b", "15 seconds"),
    (r"\bfirst\s+(?:chance|opportunity)\s+to\s+(?:pick\s+up|answer)\b|\bbefore\s+the\s+AI\s+(?:answers|steps\s+in|picks\s+up)\b", "team gets the first chance before the AI"),
    (r"\b(?:then|and\s+then)\s+(?:the\s+)?AI\s+(?:answers|takes\s+over|steps\s+in)\b|\bAI\s+answers\s+next\b", "then the AI answers"),
    # Added Dec 9, 2026 (Ryan: no "team rings, then AI picks up" order and no timeout in seconds anywhere): the call flow settings wording
    # ("Call Timeout", "Redirect to AI"), "No answer? The AI picks up", "Call rings client's team", and a made-up forwarding or overflow
    # timeout. Google's 20 second missed call rule ("stays on the line more than 20 seconds") and our "within 30 seconds" do not match: "after 20 seconds" is allowed only
    # when a charge or bill word follows it, and the scan stops at the first full stop or tag.
    (r"\bcall\s+timeouts?\b|\bredirect\s+to\s+(?:the\s+)?AI\b|\bredirect\s+to\s+a\s+new\s+phone\s+number\b", "call timeout / Redirect to AI settings wording"),
    (r"\bno\s+answer\?\s*(?:the\s+)?AI\b|\bno\s+pick-?up,\s*(?:the\s+)?AI\b|\bif\s+(?:no\s+one|nobody|the\s+team)\s+answers(?:\s+in\s+time)?,?\s+(?:the\s+call\s+)?(?:goes\s+(?:straight\s+)?to\s+the\s+)?AI\b", "no answer, then the AI picks up"),
    (r"\b(?:calls?|phones?)\s+rings?\s+(?:the\s+|your\s+|their\s+|its\s+)?(?:client|team|office|business|owner|staff)(?:'s|’s)?\b", "call rings the client's team"),
    (r"\b(?:forward|transfer|overflow|ring|rings|ringing|redirect)\w*\b[^.<>\n]{0,60}\b(?:after|at|for|in)\s+(?:about\s+|around\s+|roughly\s+)?(?!20\s*(?:s|sec|secs|seconds?)\b[^.<>\n]{0,40}(?:charg|bill))\d+\s*(?:s|sec|secs|seconds?)\b|\b\d+[\s-]*(?:s|sec|secs|seconds?)[\s-]+(?:call\s+)?timeout\b|\btimeout\s+of\s+\d+\s*(?:s|sec|seconds?)\b", "made-up timeout in seconds before forwarding or the AI"),
    # Retired Nov 21, 2026: daily and monthly summaries. Weekly lead summary and "24/7" are approved (Ryan, Dec 4, 2026, 11:42 AM ET).
    # Ryan, Dec 31, 2026, 4:30 PM ET: "I can get reviews with LSA. Well, what does that mean? The business is going to rank higher in the LSA platform... Robo calls are blocked. Spam calls are blocked. What does that mean? The business owner spends less time on bad leads."
    # This reverses the Dec 9 robocall/spam retirement and allows review-request benefit copy.
    (r"\bdaily\s+(?:lead\s+)?summar(?:y|ies)\b", "daily summary (retired Nov 21)"),
    (r"\bmonthly\s+(?:lead\s+)?summar(?:y|ies)\b", "monthly summary (retired Nov 21)"),
    # Approved wording is "AI messaging responds instantly" (Dec 3, 2026).
    (r"\bmessaging\s+repl(?:y|ies)\b", "AI messaging replies (use: AI messaging responds instantly)"),
    # Ryan, Dec 9, 2026, 12:15 PM ET: "Allow voice AI included everywhere, keep ryan@lsacommand.com off the website, remove
    # robocall blocking." The robocall retirement was reversed by Ryan on Dec 31, 2026 (quoted above).
    # "voice AI included", "weekly lead summary" and "24/7" are APPROVED and must never be listed here.
    (r"ryan@lsacommand\.com", "private email on a public page (use 989-712-4370 or lsacommand.com)"),
    # Dec 9, 2026 (Neon site review): wording that was removed from live pages and must not come back.
    (r"\bterminal\s+bot\b", "terminal bot"),
    (r"\bsee\s+it\s+on\s+your\s+own\s+LSA\s+account\b", "See it on your own LSA account"),
    # "accounts with no negative keywords" (a cited study about Google Ads accounts) is allowed; claiming LSA has none is not.
    (r"(?<!with\s)\bno\s+negative\s+keywords?\b", "no negative keywords (Performance Max can use them)"),
    (r"\branking\s+boost\b", "ranking boost promise"),
    # Dec 9, 2026 (last pass): always "within 30 seconds"; never "under 30", "sub-30" or "<30s". A quoted third party may say "in under 30 seconds".
    (r"(?<!\bin\s)\bunder[\s-]30[\s-]seconds?\b(?!\s+(?:to|of)\b)|\bunder[\s-]?30\s?s\b|\banswered\s+(?:in\s+)?under\s+30\b|\bsub[\s-]30\b|(?:&lt;|<)\s?30\s?s(?:ec(?:ond)?s?)?\b", "under 30 seconds (write within 30 seconds)"),
    # The product is LSA Command, not "the bot".
    (r"\b(?:the|our)\s+(?:LSA\s+Command\s+)?bot\b|\bLSA\s+Command\s+bot\b", "bot wording (say LSA Command)"),
    # Ryan, Dec 9, 2026, 3:05 PM ET ("Yes to all"): review replies are not a feature; spam screening stays off the site
    # (Google's own credit wording such as "spam or duplicate contacts" is fine); the uncited "20 to 30 percent of calls missed"
    # line is reworded; GoHighLevel is the only integration example, so other tools in the old mockup must not come back.
    (r"\breview[\s-]+repl(?:y|ies)\b|\brepl(?:y|ies)\s+to\s+(?:the\s+client(?:'s|’s)\s+)?reviews\b|\bAI[\s-]+generated\s+review\s+responses\b|\bAI[\s-]+generated\s+responses\s+to\s+reviews\b|\breviews\s+with\s+AI[\s-]+generated\b", "review replies (not a feature, Dec 9, 2026)"),
    (r"\bspam[\s-]+screening\b|\bscreens?\s+(?:out\s+)?spam\b|\bspam\s+(?:is|gets)\s+(?:filtered|screened)\b|\bspam[\s-]+filter(?:s|ing)?\b|\b(?:LSA\s+Command|we|the\s+AI)\s+(?:also\s+)?(?:filters?|screens?|blocks?)\s+(?:out\s+)?spam\b", "spam screening (not a feature, Dec 9, 2026)"),
    (r"\b20\s+to\s+30\s+percent\s+of\s+(?:LSA\s+)?calls\b", "uncited 20 to 30 percent of calls missed"),
    (r"\bcalendly\b|\bcallrail\b|\bdialpad\b", "integration other than GoHighLevel"),
]
DISPUTE_TARGETS = ("/blog/how-to-dispute-google-lsa-leads/", "/blog/lsa-lead-disputes-agencies/", "/tools/lsa-lead-dispute-helper/")
DISPUTE_OWN = ("blog/how-to-dispute-google-lsa-leads", "blog/lsa-lead-disputes-agencies", "tools/lsa-lead-dispute-helper")
INTERNAL_NOTES = re.compile(r"(?i)internal note|pending alex|basecamp|INTERNAL PLACEHOLDER|pending from the report owner|product comment|\[PLACEHOLDER|Social Bot")

def redirected_previews():
    """/p/<id>/<slug>/ preview folders that vercel.json 308-redirects to the live page. They are never served, so the retired
    claim and internal-note scans skip them until the folders are deleted (the GitHub push API cannot delete files)."""
    out = set()
    for r in json.loads((ROOT/"vercel.json").read_text()).get("redirects", []):
        m = re.match(r"^/(p/[^/]+/[^/]+)/?$", r.get("source", ""))
        d = r.get("destination", "")
        live_dest = d.startswith("/") and not d.startswith("/p/") and (ROOT/d.strip("/")/"index.html").exists()
        if m and "has" not in r and r.get("permanent") is True and "statusCode" not in r and live_dest: out.add(m.group(1) + "/")  # permanent:true and no statusCode override = Vercel 308, to a live page
    return out

def charge_rule_20s(t, m):
    """True when the match is Google's own 20 second missed call charge rule: the '20 seconds' is followed within 50 characters by charge or bill
    wording ("... voicemail after 20 seconds, Google can charge it") and the matched words do not send the call to the AI, the team or an
    answering service. Any other timeout claim, even in the same sentence, is still flagged."""
    k = re.search(r"\b20\s*(?:s|sec|secs|seconds?)\b", m.group(0), re.I)
    if not k or re.search(r"\bAI\b|\bteam\b|answering service|\boffice\b", m.group(0), re.I): return False
    return bool(re.search(r"charg|\bbill", t[m.start() + k.end():m.start() + k.end() + 50], re.I))

# Dec 11, 2026 (LCWC-31, Ryan's go-ahead for the comparison pages): the /compare/ pages name competitors such as CallRail
# as competitors, not as LSA Command integrations. The "integration other than GoHighLevel" ban still applies everywhere else;
# outside compare/ a mention is allowed only as the anchor text of a link to /compare/lsa-command-vs-callrail/.
COMPARE_DIR = "compare/"
def compare_page_mention(rel, t, m):
    if rel.startswith(COMPARE_DIR) and rel.endswith((".html", ".svg")): return True
    if t[max(0, m.start() - 3):m.start()].lower() == "vs-": return True
    before = t[max(0, m.start() - 160):m.start()]
    return bool(re.search(r'href="/compare/lsa-command-vs-callrail/"[^<]*$', before)) and m.group(0).lower() == "callrail"

def retired_claims():
    skip_p = redirected_previews()
    files = [p for p in ROOT.rglob("*") if p.is_file() and not ({".git", "node_modules"} & set(p.parts))
             and p.suffix in (".html", ".svg", ".js", ".json", ".txt", ".xml", ".py")
             and not p.relative_to(ROOT).as_posix().startswith(("scripts/check_seo", "scripts/image_text_manifest") + tuple(skip_p))]
    hits = 0
    pats = [(re.compile(rx, re.I), label) for rx, label in RETIRED_CLAIMS]
    for f in sorted(files):
        rel = f.relative_to(ROOT).as_posix()
        t = f.read_text(errors="replace")
        for pat, label in pats:
            for m in pat.finditer(t):
                if label.startswith("made-up timeout") and charge_rule_20s(t, m): continue
                if label.startswith("integration other than") and compare_page_mention(rel, t, m): continue
                hits += 1
                err(f"{rel}:{t.count(chr(10), 0, m.start()) + 1} retired claim ({label}): {m.group(0)!r}")
        if not rel.startswith(DISPUTE_OWN):
            for tg in DISPUTE_TARGETS:
                for m in re.finditer(r'(?:href|url|item)="(?:https://lsacommand\.com)?' + re.escape(tg), t):
                    hits += 1
                    err(f"{rel}:{t.count(chr(10), 0, m.start()) + 1} link to dispute-help page {tg}")
        if rel.startswith("p/"):
            for m in INTERNAL_NOTES.finditer(t):
                hits += 1
                err(f"{rel}:{t.count(chr(10), 0, m.start()) + 1} internal note in a public preview: {m.group(0)!r}")
    print(f"check_seo retired claims: {len(files)} files scanned ({len(skip_p)} redirected /p/ previews skipped), {hits} problems")

# Text baked into images (infographics, flowcharts, OG share images) is invisible to the scan above. On Dec 4, 2026 the retired
# "team rings first, then AI answers at 10 to 15 seconds" wording sat in served infographics while every text check passed.
# scripts/ocr_images.py reads every served image and records its text, with the image hash, in scripts/image_text_manifest.json.
# Served bytes = the decoded .b64 sidecar when one exists (the Vercel build overwrites the raw file), else the raw file.
# Banned wording found in a manifest entry fails the run (live pages and /p/ previews). In _scheduled/ it is a WARN until
# IMAGE_SCHEDULED_BLOCKS is True. An image with no current reading is read on the spot when rapidocr-onnxruntime is installed (CI
# installs it); otherwise it fails the push check and only warns in the publish run (--publish). Run scripts/ocr_images.py before pushing.
IMAGE_SCHEDULED_BLOCKS = False
IMAGE_EXTS = (".webp", ".png", ".jpg", ".jpeg")
IMAGE_SQUASHED_BANS = [  # OCR often joins words, so these match text lowercased with everything but letters and digits removed
    (r"ringsfirst|ringfirst|firsttoring", "rings first"),
    (r"(?:team|your|clients?)(?:answers?|picksup|takesthecall|gets)first|teamgetsthefirst|getsthefirstrings?", "team answers first"),
    (r"(?<!\d)(?:10|ten)(?:to|or)?(?:15|fifteen)s", "10 to 15 seconds"),
    (r"(?<!\d)(?:15|fifteen)(?:seconds?|secs?)", "15 seconds"),
    (r"nobodypicksup15|nopickupafter(?:10|15)", "no pickup after 10 to 15 seconds"),
    (r"firstchance(?:to)?(?:pickup|answer)|teamgets?(?:the)?first(?:chance|opportunity|shot)|teamfirst(?:chance|opportunity)", "first chance to pick up"),
    (r"(?:then|andthen)(?:the)?ai(?:answers|takesover|stepsin)|aianswersnext", "then the AI answers"),
]
# These image rules fail everywhere: live pages, _scheduled/ posts and /p/ previews, whatever IMAGE_SCHEDULED_BLOCKS says.
# Ryan, Dec 31, 2026, 4:30 PM ET: "I can get reviews with LSA. Well, what does that mean? The business is going to rank higher in the LSA platform... Robo calls are blocked. Spam calls are blocked. What does that mean? The business owner spends less time on bad leads."
# This reverses the Dec 9 robocall/spam retirement and allows review-request benefit copy.
IMAGE_SQUASHED_ALWAYS_BLOCK = [
    # Dec 15, 2026 (Ryan): the software costs $200 per month per client. A $175 attempt the same day was reversed; $175 and "per location"
    # pricing must not appear in any image. Text is squashed (letters and digits only), so "$175 per month per client" reads 175permonthperclient;
    # the (?<!\d) guard keeps $1,175 or $2,175 from matching.
    (r"(?<!\d)175(?:per(?:month|mo\b|client|location)|month(?:per|\b))|(?<!\d)175\w{0,8}per(?:client|location)", "$175 price (the price is $200 per month per client)"),
    (r"(?<!\d)200\w{0,10}perlocation", "$200 priced per location (say per client)"),
    # Dec 18, 2026: the Dec 16 removal took the year-end agency offer out of the page text but missed offer text baked
    # into images (the pricing post infographic banner and the "BLACK FRIDAY OFFER" chapter label on its video stills).
    (r"blackfriday|yearend(?:agency)?offer|locationslivebydecember15|firstmonthisfree", "expired Black Friday / year-end offer inside the image"),
    # Added Dec 9, 2026. Dashboard mockup items that are not approved features, and the rings-first call flow UI wording.
    (r"automateddisputeslog|disputesapprovedascredits|disputedleads|disputedtab|seedisputed|converteddisputed", "dispute dashboard item (retired)"),
    (r"monthlyperformancereport", "monthly performance report (retired daily and monthly summaries)"),
    (r"newreviews", "new reviews dashboard tile (review features retired; Ryan asked for this phrase to be banned)"),
    (r"calltimeout|redirecttoai|redirecttoanew|whoanswersfirst|nopickup|noanswerthe(?:ai|al)", "call timeout / redirect to AI settings wording"),
    (r"callrings(?:the|your)?(?:client|team|office|business)|howmanysecondsyour|teamgetsthefirst|firstchancetopick|(?:\d+|ten)to(?:\d+|fifteen)seconds|teamanswers(?:yes|no)?|ifnooneanswers", "team rings first wording"),
    (r"(?:\d+|ten)secondtimeout|timeoutof\d+", "made-up timeout in seconds"),
    (r"(?:forward|overflow|redirect|ring)(?:s|ed|ing)?(?:after|at|in)(?:about|around|roughly)?(?:\d+|ten|fifteen)(?:s|sec|secs|seconds?)", "forward or overflow after N seconds"),
    # An answer-time axis that marks 15 s (the retired "AI answers at 15 seconds"); a plain 30 s axis or Google's 20 s rule is fine.
    (r"(?<!\d)10s15s", "answer-time axis with a 15 second marker"),
    # Added Dec 9, 2026 (last pass), after a 2x OCR found these in small or sloped image text the 1x OCR missed.
    (r"(?:under|sub|lessthan|answered|responserate|rate)30s", "under 30 seconds (write within 30 seconds)"),
    (r"thebot(?!tom|tle|h)|commandbot|botreads|botwrote|botfills|bythebot", "bot wording (say LSA Command)"),
    (r"monthlyperfor|monthly(?:lead)?(?:summary|report)|daily(?:ai)?(?:lead)?(?:report|summary)", "daily or monthly summary or report (retired)"),
    (r"localwritereview|pastethisreview", "review requests (retired)"),
    (r"disputehelper|disputesfiled|filedispute", "dispute help (retired)"),
    # Added Dec 9, 2026, 3:05 PM ET (Ryan, "Yes to all"). Google's credit wording "spamorduplicatecontacts" stays allowed.
    (r"reviewrepl|repliesto(?:the)?(?:clients)?reviews|reviewswithaigenerated|aigeneratedreviewrespons", "review replies (not a feature)"),
    (r"spamscreen|screensspam|screenspam|spamisfiltered|spamgetsfiltered|spamfilter|lsacommandfiltersspam|wefilterspam|blocksspam|screens?outspam|filters?outspam|blocks?outspam", "spam screening (not a feature)"),
    (r"calendly|callrail|dialpad", "integration other than GoHighLevel")]
# SVGs can carry a raster (data:image/...;base64) whose text no text scan sees; on Dec 9, 2026 fifteen served SVGs still showed
# "Robocalls blocked" that way. Each embedded raster is a served image named "<file>.svg#raster<n>".
SVG_RASTER = re.compile(r'href="data:image/(?:webp|png|jpe?g);base64,([^"]+)"')

def image_bytes(rel):
    """Served bytes for a served_images() key: decoded .b64 sidecar, raw file, or the n-th raster embedded in an SVG."""
    import base64
    if "#raster" in rel:
        f, n = rel.split("#raster"); return base64.b64decode(SVG_RASTER.findall((ROOT/f).read_text(errors="replace"))[int(n)])
    side = ROOT/(rel + ".b64")
    return base64.b64decode(re.sub(r"\s", "", side.read_text())) if side.exists() else (ROOT/rel).read_bytes()

def served_images():
    import hashlib, base64
    out = {}
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file() or ({".git", "node_modules"} & set(p.parts)): continue
        rel = p.relative_to(ROOT).as_posix()
        if p.suffix == ".b64" and rel[:-4].lower().endswith(IMAGE_EXTS):
            try: data = base64.b64decode(re.sub(r"\s", "", p.read_text()), validate=True)
            except Exception: err(f"{rel}: not valid base64, so the image cannot be built or checked"); continue
            out[rel[:-4]] = hashlib.sha256(data).hexdigest()
        elif p.suffix.lower() in IMAGE_EXTS and not (ROOT/(rel + ".b64")).exists():
            out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
        elif p.suffix.lower() == ".svg":
            for i, b in enumerate(SVG_RASTER.findall(p.read_text(errors="replace"))):
                try: out[f"{rel}#raster{i}"] = hashlib.sha256(base64.b64decode(b)).hexdigest()
                except Exception: err(f"{rel}: embedded raster {i} is not valid base64")
    return out

# Each image is read at 1x and 2x (Dec 9, 2026): the 1x read missed small, sloped or blurred text. A manifest entry without this mode is unread.
OCR_MODE = "1x+2x"          # read at 1x and at 2x
OCR_MODE_LARGE = "1x-large"  # longest side over 2600 px: already large enough, read at 1x only
OCR_MODES = {OCR_MODE, OCR_MODE_LARGE}
_OCR = []
def _ocr_text(rel):
    """Reads one image's text (1x and 2x) with rapidocr-onnxruntime if it is installed (CI installs it); returns None if it is not."""
    try:
        import io
        from PIL import Image
        import numpy as np
        from rapidocr_onnxruntime import RapidOCR
    except Exception: return None
    if not _OCR: _OCR.append(RapidOCR())
    im = Image.open(io.BytesIO(image_bytes(rel))).convert("RGB")
    res, _ = _OCR[0](np.array(im)); text = " ".join(r[1] for r in (res or []))
    if max(im.size) <= 2600:
        res2, _ = _OCR[0](np.array(im.resize((im.size[0] * 2, im.size[1] * 2), Image.LANCZOS))); text += " || " + " ".join(r[1] for r in (res2 or []))
    return text

def image_text():
    mf = ROOT/"scripts/image_text_manifest.json"
    try: man = json.loads(mf.read_text())
    except Exception as ex: err(f"scripts/image_text_manifest.json missing or unreadable ({ex}); run scripts/ocr_images.py"); return
    if not isinstance(man, dict) or any(not isinstance(v, dict) or not re.fullmatch(r"[0-9a-f]{64}", str(v.get("sha256"))) or not isinstance(v.get("text"), str) for v in man.values()):
        err("scripts/image_text_manifest.json has a malformed entry (each needs sha256 and text); run scripts/ocr_images.py"); return
    skip_p = tuple(redirected_previews())
    imgs = {k: v for k, v in served_images().items() if not k.startswith(skip_p)}; bad = unread = 0
    pats = [(re.compile(rx), label) for rx, label in IMAGE_SQUASHED_BANS]
    hard = [(re.compile(rx), label) for rx, label in IMAGE_SQUASHED_ALWAYS_BLOCK]
    by_sha = {v.get("sha256"): v for v in man.values() if v.get("ocr") in OCR_MODES}  # a post's images keep their text reading when _scheduled/ moves them to blog/
    for rel, sha in imgs.items():
        ent = by_sha.get(sha); text = ent.get("text", "") if ent else None
        if text is None: text = _ocr_text(rel)  # no current reading: read it now when OCR is available
        if text is None:
            unread += 1
            e = (lambda m: print("WARN", m)) if ("--publish" in sys.argv or rel.startswith("_scheduled/")) else err
            e(f"{rel}: image text not read for this version (run scripts/ocr_images.py and commit the manifest)"); continue
        squashed = re.sub(r"[^a-z0-9]", "", text.lower())
        for pat, label in pats:
            if pat.search(squashed):
                bad += 1
                e = (lambda m: print("WARN", m)) if (rel.startswith("_scheduled/") and not IMAGE_SCHEDULED_BLOCKS) else err
                e(f"{rel}: retired claim inside the image ({label}); regenerate the image")
        for pat, label in hard:
            if label.startswith("integration other than") and rel.startswith(("compare/", "images/og/compare-")): continue
            if pat.search(squashed):
                bad += 1
                err(f"{rel}: retired claim inside the image ({label}); regenerate the image")
        ocr_norm = re.sub(r"(?<![\w.])[1Il][oO0][oO0]\s?%", "100%", text.replace(" || ", "\n"))  # OCR reads "100%" as "1o0%"
        for off, label, txt in calls_claim_problems(ocr_norm):
            if label.startswith("97.7% claim without"): continue  # OCR splits lines; the qualifier can land in another text box
            bad += 1
            err(f"{rel}: retired calls-answered claim inside the image ({txt!r}); fix it with scripts/claim_patch.py")
    print(f"check_seo image text: {len(imgs)} served images, {bad} with retired wording, {unread} not readable")

# Dec 9, 2026 (Neon site review). Social share images must be raster: Facebook, LinkedIn and X do not render an .svg og:image.
SOCIAL_IMG = re.compile(r'<meta\s+(?:property|name)="(og:image(?::url|:secure_url)?|twitter:image(?::src)?)"\s+content="([^"]+)"|<meta\s+content="([^"]+)"\s+(?:property|name)="(og:image|twitter:image)"', re.I)
# Case study names must link to their case study, never to the homepage.
CASE_LINK = re.compile(r'<a\s[^>]*href="(?:https://lsacommand\.com)?/"[^>]*>((?:(?!</a>).)*?Pool\s+Contractor\s+[ABC]\b(?:(?!</a>).)*?)</a>', re.I | re.S)
YT_ID = re.compile(r'(?:youtube(?:-nocookie)?\.com/(?:embed/|watch\?v=)|youtu\.be/|i\.ytimg\.com/vi/)([A-Za-z0-9_-]{11})')

def youtube_published(vid, cache):
    """YouTube publish time for a video id, cached in scripts/youtube_publish_dates.json; None when it cannot be fetched."""
    if vid in cache: return cache[vid]
    try:
        _, _, b = get(f"https://www.youtube.com/watch?v={vid}")
        m = re.search(r'"publishDate":"([^"]+)"', b) or re.search(r'itemprop="datePublished" content="([^"]+)"', b)
    except Exception: return None
    if m and TZ_RE.match(m.group(1)): cache[vid] = m.group(1)
    return cache.get(vid)

def page_guards():
    from datetime import datetime
    skip_p = tuple(redirected_previews())
    files = [p for p in ROOT.rglob("*.html") if not ({".git", "node_modules"} & set(p.parts)) and not p.relative_to(ROOT).as_posix().startswith(skip_p)]
    cp = ROOT/"scripts/youtube_publish_dates.json"
    try: cache = json.loads(cp.read_text())
    except Exception: cache = {}
    n0 = len(cache); hits = 0
    for f in sorted(files):
        rel = f.relative_to(ROOT).as_posix(); t = f.read_text(errors="replace")
        live_page = not rel.startswith(("_scheduled/", "p/"))
        for m in SOCIAL_IMG.finditer(t):
            u = (m.group(2) or m.group(3) or "").split("?")[0]
            if u.lower().endswith(".svg"):
                hits += live_page
                (err if live_page else (lambda x: print("WARN", x)))(f"{rel}:{t.count(chr(10), 0, m.start()) + 1} social image is an SVG ({m.group(1) or m.group(4)} {u}); use a PNG or JPG")
        for m in CASE_LINK.finditer(t):
            hits += 1
            err(f"{rel}:{t.count(chr(10), 0, m.start()) + 1} '{re.sub(r'<[^>]+>', '', m.group(1)).strip()[:60]}' links to the homepage; link it to its case study")
        if "--offline" in sys.argv: continue
        for b in re.finditer(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", t, re.S):
            try: data = json.loads(b.group(1))
            except Exception: continue
            for n in _nodes(data):
                if "VideoObject" not in _types(n) or not TZ_RE.match(str(n.get("uploadDate", ""))): continue
                ids = {i for k in ("embedUrl", "contentUrl", "url", "thumbnailUrl") for v in (n.get(k) if isinstance(n.get(k), list) else [n.get(k)]) for i in YT_ID.findall(str(v or ""))}
                for vid in ids:
                    pub = youtube_published(vid, cache)
                    if pub and datetime.fromisoformat(n["uploadDate"].replace("Z", "+00:00")) < datetime.fromisoformat(pub.replace("Z", "+00:00")):
                        print("WARN", f"{rel}: VideoObject uploadDate {n['uploadDate']} is before the YouTube publish date {pub} (video {vid})")
    if len(cache) != n0:
        try: cp.write_text(json.dumps(dict(sorted(cache.items())), indent=0) + "\n")
        except Exception: pass
    print(f"check_seo page guards: {len(files)} pages, {hits} problems (live SVG social images, case study links to the homepage)")

# Every post ships with its YouTube video (Ryan's rule). On Dec 9, 2026 the Jan 21 electrician post and two others were scheduled
# with no video and nothing would have stopped them. A schedule.json entry that is not held (no "hold" key, publish_at before
# 2099, no hold marker in its HTML) must embed a real YouTube video: a youtube(-nocookie).com/embed or watch?v= URL, a youtu.be
# link, or data-video-id / data-youtube-id with an 11-character id. VIDEO_ID_PENDING never counts as a video.
VIDEO_HOLD_MARKERS = ("VIDEO_ID_PENDING", "CREDIT_DOLLARS_PENDING", "[CREDIT_DOLLARS", "CREDIT_CPL_PENDING", "[CREDIT_CPL_", "[CREDIT_PERBIZ_", "CAP_SPLIT_PENDING")
YT_EMBED = re.compile(r'(?:youtube(?:-nocookie)?\.com/(?:embed/|watch\?v=)|youtu\.be/|data-(?:video|youtube)-id=")([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])')
def has_youtube(html): return any("PENDING" not in v for v in YT_EMBED.findall(html))
def entry_held(it, html): return bool(it.get("hold")) or str(it.get("publish_at", "")) >= "2099" or any(m in html for m in VIDEO_HOLD_MARKERS)
def scheduled_videos():
    sp = ROOT/"_scheduled/schedule.json"
    items = json.loads(sp.read_text()) if sp.exists() else []
    bad = 0
    for it in items:
        f = ROOT/it.get("from", "")/"index.html"
        html = f.read_text(errors="replace") if f.exists() else ""
        if entry_held(it, html) or has_youtube(html) or it.get("video_optional"): continue
        bad += 1
        err(f"{it.get('from')} (publish_at {it.get('publish_at')}) has no YouTube embed or data-youtube-id and is not held; add its video, set a hold key, or set video_optional if it publishes without a video")
    print(f"check_seo scheduled videos: {len(items)} entries, {bad} problems (non-held posts with no YouTube video)")
def video_selftest():
    """Cases are written out by hand: (entry, html, should fail)."""
    emb = '<div class="yt-facade" data-video-id="FO4wQLv96C0"></div>'
    cases = [({"publish_at": "2027-01-21T11:30:00-05:00"}, "<p>No video here.</p>", True),
             ({"publish_at": "2027-01-21T11:30:00-05:00"}, '<a href="https://www.youtube.com/watch?v=PENDING_ABC">Watch</a>', True),
             ({"publish_at": "2027-01-21T11:30:00-05:00"}, emb, False),
             ({"publish_at": "2027-01-21T11:30:00-05:00"}, '<iframe src="https://www.youtube-nocookie.com/embed/U78Vq9k--A4"></iframe>', False),
             ({"publish_at": "2027-01-21T11:30:00-05:00"}, '<div data-youtube-id="WX46HG8oaD8"></div>', False),
             ({"publish_at": "2027-01-21T11:30:00-05:00", "hold": "HELD until the video exists"}, "<p>No video here.</p>", False),
             ({"publish_at": "2027-01-21T11:30:00-05:00"}, '<div class="yt-facade" data-video-id="VIDEO_ID_PENDING"></div>', False),
             ({"publish_at": "2099-12-31T11:30:00-05:00"}, "<p>No video here.</p>", False),
             ({"publish_at": "2027-01-21T11:30:00-05:00"}, '<img src="/blog/x/x-video-thumbnail.webp" alt="video">', True),
             ({"publish_at": "2026-12-21T11:30:00-05:00", "video_optional": True}, "<p>No video here.</p>", False)]
    out = []
    for it, html, should_fail in cases:
        fails = not (entry_held(it, html) or has_youtube(html) or it.get("video_optional"))
        if fails != should_fail: out.append(f"video check {html[:50]!r} {it}: expected {'fail' if should_fail else 'pass'}")
    return out

# Dec 15, 2026: a slot move (eligibility Jan 14 -> Feb 11) detached the post from its mapped video AcHbTlGufdw, because a held post
# with VIDEO_ID_PENDING looked like a post with no video. _scheduled/video-map.json now records which video belongs to which post.
# Fails when: two schedule entries claim the same slot (2099 "date TBD" placeholders excepted); a mapped post's publish_at differs from
# its video's youtube_live_at; a mapped post's page embeds a different real video id; a mapped slug has no schedule entry and is not live.
def slot_problems(items, vmap, html_of, live_slugs=()):
    out, seen = [], {}
    for it in items:
        pa, slug = str(it.get("publish_at", "")), it.get("to", "").split("/")[-1]
        if pa >= "2099": continue
        if pa in seen: out.append(f"two posts claim the slot {pa}: {seen[pa]} and {slug}; one slot holds one post")
        seen[pa] = slug
    by_slug = {it.get("to", "").split("/")[-1]: it for it in items}
    for slug, v in vmap.items():
        it = by_slug.get(slug)
        if it is None:
            if slug not in live_slugs: out.append(f"video-map.json maps {v.get('video_id')} to {slug}, which is neither scheduled nor live")
            continue
        if str(v.get("youtube_live_at", ""))[:1].isdigit() and str(it.get("publish_at")) != v.get("youtube_live_at"):  # "TBD" = go-live not decided
            out.append(f"{slug} publish_at {it.get('publish_at')} is detached from its video {v.get('video_id')} (YouTube live {v.get('youtube_live_at')}); move both or update video-map.json")
        ids = [i for i in YT_EMBED.findall(html_of(it)) if "PENDING" not in i]
        if ids and v.get("video_id") not in ids: out.append(f"{slug} embeds {sorted(set(ids))} but video-map.json maps {v.get('video_id')}")
    return out
def schedule_slots():
    sp, vp = ROOT/"_scheduled/schedule.json", ROOT/"_scheduled/video-map.json"
    items = json.loads(sp.read_text()) if sp.exists() else []
    vmap = json.loads(vp.read_text()).get("videos", {}) if vp.exists() else {}
    def html_of(it):
        f = ROOT/it.get("from", "")/"index.html"
        return f.read_text(errors="replace") if f.exists() else ""
    live = {p.name for p in (ROOT/"blog").iterdir() if p.is_dir()} if (ROOT/"blog").exists() else set()
    probs = slot_problems(items, vmap, html_of, live)
    for p in probs: err("schedule slots: " + p)
    print(f"check_seo schedule slots: {len(items)} entries, {len(vmap)} mapped videos, {len(probs)} problems (shared slots, posts detached from their video)")
def slot_selftest():
    vm = {"a": {"video_id": "AcHbTlGufdw", "youtube_live_at": "2027-01-14T11:30:00-05:00"}}
    e = lambda slug, pa, **k: dict({"to": "blog/" + slug, "publish_at": pa}, **k)
    cases = [([e("a", "2027-01-14T11:30:00-05:00", hold="x")], "", False),
             ([e("a", "2027-02-11T11:30:00-05:00", hold="x")], "", True),
             ([e("a", "2027-01-14T11:30:00-05:00"), e("b", "2027-01-14T11:30:00-05:00")], "", True),
             ([e("a", "2027-01-14T11:30:00-05:00"), e("b", "2099-12-31T11:30:00-05:00"), e("c", "2099-12-31T11:30:00-05:00")], "", False),
             ([e("a", "2027-01-14T11:30:00-05:00")], '<div class="yt-facade" data-video-id="WX46HG8oaD8"></div>', True),
             ([e("a", "2027-01-14T11:30:00-05:00")], '<div class="yt-facade" data-video-id="AcHbTlGufdw"></div>', False),
             ([e("b", "2027-01-14T11:30:00-05:00")], "", True)]
    out = []
    for items, html, should_fail in cases:
        if bool(slot_problems(items, vm, lambda it: html)) != should_fail: out.append(f"slot check {items}: expected {'fail' if should_fail else 'pass'}")
    vt = {"t": {"video_id": "LO1Lor6cJqI", "youtube_live_at": "TBD"}}  # go-live TBD: date not compared, embedded id still checked
    for html, should_fail in [('<div class="yt-facade" data-video-id="LO1Lor6cJqI"></div>', False), ('<div class="yt-facade" data-video-id="WX46HG8oaD8"></div>', True)]:
        if bool(slot_problems([e("t", "2026-12-18T11:30:00-05:00", hold="x")], vt, lambda it: html)) != should_fail: out.append(f"slot check TBD {html}: expected {'fail' if should_fail else 'pass'}")
    return out

# Dec 11, 2026 (Gemini Neon review of all 44 blog posts, Job 62). Template regressions that every other check missed:
# 1. Six posts carried an editor note "<!-- To embed after the video is live: replace the marker below with <figure ...><iframe ...> ... -->".
#    Browsers hide it, but text extractors and answer engines end a comment at the first ">" and printed "and add VideoObject schema. -->".
#    So a served page may not hold a comment with markup inside it, and no "-->" may survive outside comments, scripts and styles.
# 2. A post quoted Google's UK support number. The only phone number allowed on a public page is 989-712-4370 (tel:+19897124370);
#    561-861-3238 is banned in every spelling. 555-01xx style fictional numbers in form placeholders are allowed.
# 3. A served image was named "...-bot-fills-out-...". "Bot" wording is banned, so a served image file name, or a page reference to one,
#    may not contain the word bot (bottom, robot and similar are fine).
# 4. About 300 outbound citations used a brand as the whole anchor ("Source: Google Ads Help", "SER", "Watch on YouTube"). Ryan's rule
#    (Dec 3, 2026): an outbound link's anchor is the keyword the linked page targets, never the brand name or a word like "study".
# 5. A visible "Updated" date must match the BlogPosting dateModified date.
HOLD_COMMENT = re.compile(r"^\s*(?:CREDIT_DOLLARS_PENDING|CREDIT_CPL_PENDING|CAP_SPLIT_PENDING|VIDEO_ID_PENDING)")
def leaked_comment_problems(html_text):
    """Problems a naive HTML-to-text reader would print: comments holding markup, and a '-->' left in visible text."""
    out = []
    for m in re.finditer(r"<!--(.*?)-->", html_text, re.S):
        if ("<" in m.group(1) or ">" in m.group(1)) and not HOLD_COMMENT.match(m.group(1)):
            out.append(f"HTML comment holds markup, which text readers print: {m.group(0)[:70]!r}")
    vis = re.sub(r"<!--.*?-->", "", html_text, flags=re.S)
    vis = re.sub(r"<(script|style)\b.*?</\1>", "", vis, flags=re.S | re.I)
    for m in re.finditer(r"-->|--&gt;|&lt;!--", vis):
        out.append(f"comment marker in visible text: {vis[max(0, m.start() - 50):m.end()]!r}")
    return out
PHONE_RX = re.compile(r"(?<![\w/=.%-])(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?![\w])|(?<![\w/])0\d{2,4}[\s-]\d{3}[\s-]\d{3,4}(?![\w])|\+44[\s\d]{9,14}|\+\d{2,3}[\s-]\d[\d\s-]{7,14}\d")
def phone_problems(text):
    out = []
    t = re.sub(r'data:[a-z/+.-]+;base64,[A-Za-z0-9+/=]+', "", text)
    for m in PHONE_RX.finditer(t):
        digits = re.sub(r"\D", "", m.group(0))
        if digits in ("9897124370", "19897124370") or re.fullmatch(r"1?555\d{7}", digits) and digits[-7:-4] == "555": continue
        out.append(f"phone number that is not 989-712-4370: {m.group(0).strip()!r}")
    for m in re.finditer(r'(?:tel|sms):([+\d(][^"\'?&<\s]*)', t):
        if re.sub(r"\D", "", m.group(1)) not in ("19897124370", "9897124370"): out.append(f"tel/sms link to a number that is not 989-712-4370: {m.group(0)!r}")
    if re.search(r"561\D{0,3}861\D{0,3}3238", t): out.append("the GoHighLevel number 561-861-3238")
    return out
BOT_NAME = re.compile(r"(?:^|[^a-z])(?:chat)?bots?(?:[^a-z]|$)", re.I)
IMG_REF = re.compile(r'(?:src|href|content|srcset|"url"|"contentUrl"|"thumbnailUrl")\s*[=:]\s*"([^"]+\.(?:webp|png|jpe?g|gif|svg|avif))"', re.I)
def bot_image_problems(names):
    return [f"image file name contains the word bot: {n}" for n in names if BOT_NAME.search(n.rsplit("/", 1)[-1].rsplit(".", 1)[0])]
BRAND_ANCHOR = re.compile(r"^(?:Sources?:\s*)?\(?(?:Google(?:['’]s)?(?: Ads| Local Services| Advertising Policies)? Help|Local Services Help|Google Ads policy|Google Ads API (?:docs|documentation)|Google|Google['’]s (?:help page|source)|SER|Search Engine Roundtable|Search Engine Journal|Search Engine Land|PPC Land|Sterling Sky|SearchLight Digital|WebFX|Valley Marketing Group|Invoca|ServiceTitan|LocaliQ|WordStream|YouTube|Watch on YouTube|help page|report|reports|reported|announced|study|this study|source|here|this article|click here|read more)(?:,? (?:on )?\(?(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4}\)?)?\)?\.?$", re.I)
def brand_anchor_problems(html_text):
    out = []
    body = re.sub(r"<!--.*?-->", "", html_text, flags=re.S)
    for m in re.finditer(r'<a\s[^>]*href="(https?://(?!(?:www\.)?lsacommand\.com)[^"]+)"[^>]*>(.*?)</a>', body, re.S):
        a = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(2))).strip()
        if a and BRAND_ANCHOR.match(a): out.append(f"outbound link uses a brand or generic word as its anchor ({a!r} -> {m.group(1)[:70]}); use the keyword the linked page targets")
    return out
def updated_date_problems(html_text):
    vis = re.search(r'Updated <time datetime="(\d{4}-\d\d-\d\d)"', html_text)
    if not vis: return []
    for m in re.finditer(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", html_text, re.S):
        try: data = json.loads(m.group(1))
        except Exception: continue
        for n in _nodes(data):
            if _types(n) & ARTICLE_TYPES and n.get("datePublished") and n.get("dateModified"):
                if str(n["dateModified"])[:10] != vis.group(1): return [f"visible Updated date {vis.group(1)} does not match BlogPosting dateModified {str(n['dateModified'])[:10]}"]
                return []
    return []
_MN_COMMENT = re.compile(r"<!--.*?-->", re.S)
MOBILE_MENU_PATHS = ("/agencies/", "/what-you-get/", "/pricing/", "/case-studies/", "/industries/", "/lsa-notes-and-notifications/", "/tools/", "/tools/lsa-account-health-grader/", "/resources/", "/blog/")
# Dec 16, 2026: an automated edit pass left near-duplicate paragraphs in post bodies (the same paragraph two or three times).
# Flags a <p> or <li> of 12+ words whose first 12 words repeat inside the article body. FAQ answers, Key takeaways, summary
# and CTA asides, pull quotes, tables, related lists and figures are left out, since a takeaway or FAQ answer may restate the body on purpose.
DUP_SKIP = re.compile(r'<(aside|section|details|dl|table|figure|nav|script|style)\b.*?</\1>|<div class="(?:faq|pull-quote)".*?</div>', re.S | re.I)
def duplicate_paragraph_problems(html_text):
    m = re.search(r'<div class="article-body">(.*?)</article>', html_text, re.S)
    if not m: return []
    body = DUP_SKIP.sub(" ", m.group(1))
    seen, probs = {}, []
    for blk in re.findall(r'<(?:p|li)\b[^>]*>(.*?)</(?:p|li)>', body, re.S | re.I):
        words = re.sub(r"[^a-z0-9 ]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", blk)).lower().replace("\u2019", "'")).split()
        if len(words) < 12: continue
        k = " ".join(words[:12])
        if k in seen and seen[k] == 1:
            probs.append(f"duplicate paragraph in the article body: {' '.join(words[:12])!r}...")
        seen[k] = seen.get(k, 0) + 1
    return probs

def mobile_nav_problems(html_text):
    """Every page with a site header must load the shared mobile menu (/mobile-nav.css + /mobile-nav.js). Dec 14, 2026: the Blog link was hidden on phones because the header had no menu; python3 scripts/mobile_nav.py --apply adds the include."""
    clean = _MN_COMMENT.sub("", html_text)
    if not re.search(r"<header\b", clean, re.I): return []
    out = []
    if not re.search(r"""<script[^>]+src=["']/mobile-nav\.js(?:\?[^"']*)?["']""", clean, re.I): out.append("has a header but does not load /mobile-nav.js (mobile menu); run python3 scripts/mobile_nav.py --apply")
    if not re.search(r"""<link[^>]+href=["']/mobile-nav\.css(?:\?[^"']*)?["']""", clean, re.I): out.append("has a header but does not load /mobile-nav.css (mobile menu); run python3 scripts/mobile_nav.py --apply")
    return out
def mobile_nav_file_problems(js, css):
    out = []
    if not js.strip(): out.append("mobile-nav.js is missing or empty")
    else:
        for need in ("aria-expanded", "aria-controls", "aria-current", "Escape", "data-mnav-own", "createElement('nav')", "mnav-desk", "data-audit-app"):
            if need not in js: out.append(f"mobile-nav.js lost {need}")
        for pth in MOBILE_MENU_PATHS:
            if not re.search(r"""["']""" + re.escape(pth) + r"""["']""", js): out.append(f"mobile-nav.js menu no longer lists {pth}")
    if not css.strip(): out.append("mobile-nav.css is missing or empty")
    else:
        for need in ("1023px", ".mnav-toggle", ".mnav-panel", ".mnav-scrim", "focus-visible", "mnav-header{z-index:90;background:#fff", "a.mnav-desk", ".site-header nav{flex-wrap:nowrap"):
            if need not in css: out.append(f"mobile-nav.css lost {need}")
    return out
def mobile_nav_files():
    rd = lambda n: (ROOT/n).read_text(encoding="utf-8") if (ROOT/n).exists() else ""
    return mobile_nav_file_problems(rd("mobile-nav.js"), rd("mobile-nav.css"))

def template_guards():
    skip_p = tuple(redirected_previews()); hits = 0
    served_text = [p for p in ROOT.rglob("*") if p.is_file() and not ({".git", "node_modules", "scripts"} & set(p.parts))
                   and p.suffix in (".html", ".svg", ".js", ".json", ".xml", ".txt") and not p.relative_to(ROOT).as_posix().startswith(skip_p)
                   and p.name not in ("vercel.json", "package.json", "package-lock.json")]
    for f in sorted(served_text):
        rel = f.relative_to(ROOT).as_posix(); t = f.read_text(errors="replace")
        e = (lambda m: print("WARN", m)) if ("--publish" in sys.argv and rel.startswith("_scheduled/")) else err
        probs = phone_problems(t)
        if f.suffix == ".html":
            probs += leaked_comment_problems(t) + updated_date_problems(t) + mobile_nav_problems(t)
            if "cdn.tailwindcss.com" in t: probs.append("page loads the Tailwind CDN script (slow on mobile); link a CSS file built by scripts/build_css.py instead")
            if rel.startswith(("blog/", "_scheduled/")): probs += brand_anchor_problems(t) + duplicate_paragraph_problems(t)
            probs += [f"page references {u}, whose file name contains the word bot" for u in IMG_REF.findall(t) if bot_image_problems([u.split("?")[0]])]
        for pr in probs: hits += 1; e(f"{rel}: {pr}")
    for pr in mobile_nav_files(): hits += 1; err(pr)
    sys.path.insert(0, str(ROOT/"scripts")); import build_css  # built Tailwind CSS must match the classes on its pages
    for pr in build_css.problems(): hits += 1; err(pr)
    import inline_home_css  # homepage inlines its first-screen CSS; the inline copies must match the built files
    for page in inline_home_css.PAGES:
        for pr in inline_home_css.problems(page, (ROOT/page).read_text(encoding="utf-8")): hits += 1; err(pr)
    imgs = [p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file() and not ({".git", "node_modules"} & set(p.parts))
            and re.search(r"\.(?:webp|png|jpe?g|gif|svg|avif)(?:\.b64)?$", p.name, re.I) and not p.relative_to(ROOT).as_posix().startswith(skip_p)]
    for pr in bot_image_problems([i[:-4] if i.endswith(".b64") else i for i in imgs]): hits += 1; err(pr)
    print(f"check_seo template guards: {len(served_text)} served text files, {len(imgs)} images, {hits} problems (leaked comments, phone numbers, bot image names, brand anchors, duplicate paragraphs, Updated dates, mobile menu include, Tailwind CDN, stale built CSS and stale inline CSS)")
def template_selftest():
    """Cases are written out by hand: (function, input, should report a problem)."""
    cases = [
        (duplicate_paragraph_problems, '<div class="article-body"><p>Google charges for a lead when the customer stays on the line for more than twenty seconds during hours.</p><h2>X</h2><p>Google charges for a lead when the customer stays on the line for more than twenty seconds during hours. Also check the bill.</p></div></article>', True),
        (duplicate_paragraph_problems, '<div class="article-body"><p>Google charges for a lead when the customer stays on the line for more than twenty seconds during hours.</p><p>A different paragraph that has plenty of words in it to pass the twelve word floor.</p></div></article>', False),
        (duplicate_paragraph_problems, '<div class="article-body"><aside class="note-box key-takeaways"><ul><li>Google charges for a lead when the customer stays on the line for more than twenty seconds during hours.</li></ul></aside><p>Google charges for a lead when the customer stays on the line for more than twenty seconds during hours.</p><div class="faq"><details><summary>Q</summary><p>Google charges for a lead when the customer stays on the line for more than twenty seconds during hours.</p></details></div></div></article>', False),
        (duplicate_paragraph_problems, '<div class="article-body"><p>Short line.</p><p>Short line.</p></div></article>', False),
        (duplicate_paragraph_problems, '<div class="article-body"><p>A rescued call is an LSA call the business missed that LSA Command answered for it.</p><div class="pull-quote"><p>A rescued call is an LSA call the business missed that LSA Command answered for it.</p></div></div></article>', False),
        (leaked_comment_problems, '<p>Hi</p><!-- To embed: replace the marker below with <figure class="video"><iframe src="x"></iframe></figure> and add VideoObject schema. -->', True),
        (leaked_comment_problems, "<p>and add VideoObject schema. --></p>", True),
        (leaked_comment_problems, "<!-- YOUTUBE_EMBED: video-1 --><p>Fine</p><!-- LSA-BOOK-CTA top START -->", False),
        (leaked_comment_problems, '<!-- CREDIT_DOLLARS_PENDING: fill with python3 scripts/fill_credit_dollars.py <whole dollars> --><p>x</p>', False),
        (leaked_comment_problems, "<script>var a = '-->';</script><p>ok</p>", False),
        (phone_problems, "<p>For Europe, Google lists UK English 0800 026 8043.</p>", True),
        (phone_problems, "<p>Call 561-861-3238</p>", True),
        (phone_problems, '<a href="tel:+15618613238">Call</a>', True),
        (phone_problems, "<p>Call (212) 555-1234 today</p>", True),
        (phone_problems, '<p>Call or text <a href="tel:+19897124370">989-712-4370</a> or +1-989-712-4370.</p>', False),
        (phone_problems, '<input placeholder="(555) 555-0123">', False),
        (phone_problems, '<time datetime="2026-12-03">December 3, 2026</time> 2026-12-03T11:30:00-05:00', False),
        (lambda n: bot_image_problems([n]), "blog/x/lsa-leads-bot-fills-out-lead-summary.webp", True),
        (lambda n: bot_image_problems([n]), "blog/x/chatbot-reply.png", True),
        (lambda n: bot_image_problems([n]), "blog/x/lsa-leads-lsa-command-fills-out-lead-summary.webp", False),
        (lambda n: bot_image_problems([n]), "blog/x/bottom-cta-robots-abbott.png", False),
        (brand_anchor_problems, '<a href="https://support.google.com/localservices/answer/7195435">Source: Google Local Services Help</a>', True),
        (brand_anchor_problems, '<a href="https://www.seroundtable.com/x.html">SER</a>', True),
        (brand_anchor_problems, '<a href="https://www.youtube.com/watch?v=U78Vq9k--A4">Watch on YouTube</a>', True),
        (brand_anchor_problems, '<a href="https://www.seroundtable.com/x.html">Search Engine Roundtable, July 21, 2026</a>', True),
        (brand_anchor_problems, '<a href="https://example.com/s">this study</a>', True),
        (brand_anchor_problems, 'Source: <a href="https://support.google.com/localservices/answer/7195435">how LSA leads are charged</a> (Local Services Help)', False),
        (brand_anchor_problems, '<a href="https://www.youtube.com/watch?v=U78Vq9k--A4">Google LSA Negative Keywords: One Bad Lead, Whole Trade (2026)</a>', False),
        (brand_anchor_problems, '<a href="https://lsacommand.com/pricing/">Google</a>', False),
        (mobile_nav_problems, '<head></head><body><header><nav><a href="/blog/">Blog</a></nav></header>', True),
        (mobile_nav_problems, '<head><link rel="stylesheet" href="/mobile-nav.css?v=1"></head><body><header></header>', True),
        (mobile_nav_problems, '<head><script src="/mobile-nav.js?v=1"></script></head><body><header></header>', True),
        (mobile_nav_problems, '<head><link rel="stylesheet" href="/mobile-nav.css?v=1"><script src="/mobile-nav.js?v=1"></script></head><body><header></header>', False),
        (mobile_nav_problems, '<head></head><body><h1>Redirecting</h1></body>', False),
        (mobile_nav_problems, '<head><!-- <script src="/mobile-nav.js"></script> --><link rel="stylesheet" href="/mobile-nav.css"></head><body><header></header>', True),
        (mobile_nav_problems, "<head><link rel='stylesheet' href='/mobile-nav.css?v=2'><script src='/mobile-nav.js?v=2'></script></head><body><HEADER></HEADER>", False),
        (mobile_nav_problems, '<!-- <header> old header --><p>No header here</p>', False),
        (mobile_nav_problems, '<head></head><body><HEADER><nav></nav></HEADER>', True),
        (updated_date_problems, '<p class="article-meta">Updated <time datetime="2026-11-14">Nov 14</time></p><script type="application/ld+json">{"@type": "BlogPosting", "datePublished": "2026-07-02T11:30:00-04:00", "dateModified": "2026-12-03T10:00:00-05:00"}</script>', True),
        (updated_date_problems, '<p class="article-meta">Updated <time datetime="2026-12-03">Dec 3</time></p><script type="application/ld+json">{"@type": "BlogPosting", "datePublished": "2026-07-02T11:30:00-04:00", "dateModified": "2026-12-03T10:00:00-05:00"}</script>', False),
    ]
    out = [f"template check {getattr(fn, '__name__', 'fn')} {inp[:60]!r}: expected {'a problem' if want else 'no problem'}" for fn, inp, want in cases if bool(fn(inp)) != want]
    good_js = "aria-expanded aria-controls aria-current Escape data-mnav-own createElement('nav') mnav-desk data-audit-app " + " ".join("'" + x + "'" for x in MOBILE_MENU_PATHS)
    good_css = "@media (max-width:1023px){.mnav-toggle{} .mnav-panel{} .mnav-scrim{} :focus-visible{} html.mnav-open .mnav-header{z-index:90;background:#fff}} header nav a.mnav-desk{} .site-header nav{flex-wrap:nowrap}"
    for label, js_t, css_t, want in (("complete files", good_js, good_css, False), ("empty js", "", good_css, True), ("js lost Escape", good_js.replace("Escape", ""), good_css, True),
                                      ("js lost /blog/", good_js.replace("'/blog/'", ""), good_css, True), ("js lost Grader path", good_js.replace("'/tools/lsa-account-health-grader/'", ""), good_css, True), ("js lost aria-current", good_js.replace("aria-current", ""), good_css, True), ("css lost opaque open header", good_js, good_css.replace(";background:#fff", ""), True), ("css lost 1280 one-row rule", good_js, good_css.replace("flex-wrap:nowrap", ""), True), ("css lost breakpoint", good_js, good_css.replace("1023px", ""), True), ("empty css", good_js, "", True)):
        if bool(mobile_nav_file_problems(js_t, css_t)) != want: out.append(f"mobile_nav_file_problems {label}: expected {'a problem' if want else 'no problem'}")
    got = []; parse_ld("x.html", '{"@type": "BlogPosting", "headline": "broken" "x"}', got.append)
    if not got: out.append("parse_ld did not report a broken JSON-LD block")
    got2 = []; parse_ld("x.html", '{"@type": "BlogPosting"}', got2.append)
    if got2: out.append("parse_ld reported a valid JSON-LD block")
    return out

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

# Dec 15, 2026 (Ryan): the software costs $200 per month per client. Earlier that day a change to $175 per month per location was made and
# then reversed ("don't make it $175"). This check keeps the number from drifting again: a "$175" (or a price/lowPrice/highPrice of 175 in
# JSON-LD) that is an LSA Command price fails the run in every live page, /p/ preview, _scheduled/ post, script and text file, and so does
# pricing worded "per location". $200 per month per client is the correct price and passes. "$175" is fine where it is not our price,
# such as a cost-per-lead example (PRICE_OK_CONTEXT).
PRICE_CONTEXT = re.compile(r"per\s+(?:month|mo\b|client|location)|/\s?(?:mo\b|month)|a\s+month|monthly|flat\s+(?:price|fee|rate)|LSA\s+Command|pricing|software|subscription|per\s+seat|every\s+feature", re.I)
PRICE_OK_CONTEXT = re.compile(r"threshold|budget|cost\s+per|per\s+booked|per\s+lead|per\s+job|illustration|Account\s+reaches|credit|charged|bid|retainer|management\s+fee|ad\s+spend", re.I)
PRICE_175 = re.compile(r"(?:\$|&#36;|&dollar;|USD\s?)\s?175(?![\d,]|\.\d)(?!\s?(?:k\b|thousand))", re.I)
PRICE_JSONLD_175 = re.compile(r'"(?:price|lowPrice|highPrice)"\s*:\s*"?175(?:\.0+)?"?(?![\d.])')
PRICE_PER_LOCATION = re.compile(r"\$\s?200[^<>\n]{0,25}\bper\s+location\b|\bper\s+location\b[^<>\n]{0,12}\$\s?200\b|>\s*Per location,? per month\s*<|One price per location\.", re.I)

# Dec 18, 2026, 8:58 AM ET (Ryan, via Grok Bot): "Allow per location in the new articles". Blog posts, _scheduled/ posts and
# /p/ previews may say "$200 per month per location". Every other page, including /pricing, keeps "$200 per month per client",
# and $175 stays banned everywhere.
PER_LOCATION_OK_DIRS = ("blog/", "_scheduled/", "p/")
def per_location_allowed(rel): return str(rel).startswith(PER_LOCATION_OK_DIRS)

def price_problems(t, rel=""):
    """(offset, label, text) for each wrong price in t. Pure function so selftest can exercise it.
    rel is the file path; per-location wording is allowed only in blog posts, _scheduled/ posts and /p/ previews."""
    out = []
    for m in PRICE_JSONLD_175.finditer(t): out.append((m.start(), "JSON-LD price of 175 (the price is 200)", m.group(0)))
    for m in PRICE_175.finditer(t):
        ctx = t[max(0, m.start() - 90):m.end() + 90]
        if PRICE_OK_CONTEXT.search(ctx) and not re.search(r"LSA\s+Command|per\s+month|/\s?mo", t[max(0, m.start() - 40):m.end() + 40], re.I): continue
        if PRICE_CONTEXT.search(t[max(0, m.start() - 70):m.end() + 70]): out.append((m.start(), "$175 price (the price is $200 per month per client)", m.group(0)))
    if not per_location_allowed(rel):
        for m in PRICE_PER_LOCATION.finditer(t): out.append((m.start(), "priced per location (say per client; allowed only in blog posts, _scheduled/ posts and /p/ previews)", m.group(0)))
    return out

def price_check():
    skip_p = redirected_previews()
    files = [p for p in ROOT.rglob("*") if p.is_file() and not ({".git", "node_modules"} & set(p.parts))
             and p.suffix in (".html", ".svg", ".js", ".json", ".txt", ".xml", ".md")
             and not p.relative_to(ROOT).as_posix().startswith(("scripts/check_seo", "scripts/image_text_manifest") + tuple(skip_p))]
    hits = 0
    for f in sorted(files):
        rel = f.relative_to(ROOT).as_posix()
        t = f.read_text(errors="replace")
        for off, label, txt in price_problems(t, rel):
            hits += 1; err(f"{rel}:{t.count(chr(10), 0, off) + 1} {label}: {txt!r}")
    print(f"check_seo price: {len(files)} files scanned, {hits} problems")

def price_selftest():
    must_flag = ["$175 per month per client", "Flat price: $175/month", "LSA Command is $175 a month", '"price": "175"', '"lowPrice":175', "just &#36;175 per month for every feature",
                 "The software costs $175."]
    # Per-location wording: flagged outside articles (for example pricing/index.html), allowed in blog/, _scheduled/ and p/.
    per_location = ["$200 per month per location", "$200/month per location", "Pricing is $200 per location, per month", '<p class="per">Per location, per month</p>', "One price per location. Everything included."]
    must_pass = ["$200 per month per client", "$200/month per client", "LSA Command costs $200 per month per client.", "Account reaches $75 in charges: the card is charged and the threshold rises to $200",
                 "<td>$1,400</td><td>$6,080</td><td>$200</td>", "Cost per lead (illustration) $175 per booked job", "5 clients $1,000 per month", "10 clients $2,000 per month",
                 "a $1,175 per month retainer", "$2,175 per month", "One fee per client per month for management", '"price": "200"', '"price": "0"', "Your agency charges a management fee of $175 per client", "$17,500 per month", "One price per client. Everything included."]
    bad = [f"price check missed {t!r}" for t in must_flag if not price_problems(t)]
    bad += [f"price check wrongly flagged {t!r}: {price_problems(t)[0][1]}" for t in must_pass if price_problems(t)]
    bad += [f"price check missed per-location wording outside articles {t!r} ({rel})" for t in per_location for rel in ("pricing/index.html", "index.html", "") if not price_problems(t, rel)]
    bad += [f"price check wrongly flagged per-location wording in an article {t!r} ({rel})" for t in per_location for rel in ("blog/x/index.html", "_scheduled/x/index.html", "p/tok/x/index.html") if price_problems(t, rel)]
    bad += [f"price check missed $175 in an article ({rel})" for rel in ("blog/x/index.html", "_scheduled/x/index.html", "p/tok/x/index.html") if not price_problems("$175 per month per client", rel)]
    return bad

# Dec 17, 2026, 1:05 PM ET (Ryan, via Grok Bot): the calls-answered claim is "97.7% of calls answered within 30 seconds when AI answers first*",
# always with the qualifier and with the small-print footnote on the same page (wording in scripts/site_claims.json; the footnote is added by
# scripts/claim_footnote.py). The headline is "24/7 AI answering, even when your team can't pick up." Never round up: this check fails the run
# in every live page, /p/ preview, _scheduled/ post, SVG, script and text file on a "95%+", "98%" or "100%" calls-answered claim, a variant
# ("answers 100% of calls", "every call answered within 30 seconds"), or a 97.7% claim without "when AI answers first". It also fails any page
# that shows the proof line without the footnote, and (in image_text) any served image whose OCR text carries one of these claims.
# Case-study results stay allowed because they are measured figures ("went from 28% to 100%", "98% in March and 100% in April") and so do
# unrelated uses of 100% (CSS widths, "rate 100% of leads"). YouTube chapter titles are skipped because they must match the video chapters.
CALLS_100 = re.compile(r"(?<!% to )(?<!% and )(?<!% \u2192 )(?<!%> )(?<!Start at )(?<!Break )(?<![\d.])100\s?%(?=(?: of)?(?:\s+[\w'\u2019&;\\-]+){0,6}?\s+(?:calls?|answered)\b)", re.I)
CALLS_95 = re.compile(r"(?<![\d.])95\s?%\s?\+")
CALLS_98 = re.compile(r"(?<!% to )(?<!% and )(?<!then )(?<![\d.])98\s?%(?=(?: of)?(?:\s+[\w'\u2019&;\\-]+){0,6}?\s+(?:calls?|answered)\b)", re.I)
CALLS_NOQUAL = re.compile(r"(?<![\d.])97\.7\s?%(?=(?: of)?(?:\s+[\w'\u2019&;\\-]+){0,8}?\s+(?:calls?|answered)\b)(?![^\n]{0,300}?when AI answers first)", re.I)
CALLS_EVERY = re.compile(r"\b(?:every|each)\s+(?:google\s+)?(?:lsa\s+)?calls?\s+(?:is\s+|gets\s+)?answered\s+within\s+30\s+seconds|\b(?:answers?|answering)\s+every\s+(?:google\s+)?(?:lsa\s+)?calls?\s+within\s+30\s+seconds", re.I)

def calls_claim_problems(t):
    """(offset, label, text) for each retired calls-answered claim in t. Pure function so selftest can exercise it."""
    out = []
    say = "(say 97.7% of calls answered within 30 seconds when AI answers first*, see scripts/site_claims.json)"
    for rx, label in ((CALLS_100, f"100% calls answered claim {say}"), (CALLS_EVERY, f"every-call-answered claim {say}"),
                      (CALLS_95, f"95%+ calls claim {say}"), (CALLS_98, f"98% calls claim, 97.7% rounded up {say}"),
                      (CALLS_NOQUAL, f"97.7% claim without 'when AI answers first' {say}")):
        for m in rx.finditer(t):
            ls = t.rfind("\n", 0, m.start()) + 1; le = t.find("\n", m.end()); le = len(t) if le < 0 else le
            if "youtube.com/watch" in t[ls:le] or '"@type": "Clip"' in t[ls:le]: continue
            out.append((m.start(), label, m.group(0)))
    return out

def calls_claim_check():
    skip_p = redirected_previews()
    files = [p for p in ROOT.rglob("*") if p.is_file() and not ({".git", "node_modules"} & set(p.parts))
             and p.suffix in (".html", ".svg", ".js", ".json", ".txt", ".xml", ".md", ".py")
             and not p.relative_to(ROOT).as_posix().startswith(("scripts/check_seo", "scripts/image_text_manifest", "scripts/claim_patch_overrides") + tuple(skip_p))]
    hits = 0
    for f in sorted(files):
        rel = f.relative_to(ROOT).as_posix()
        t = f.read_text(errors="replace")
        for off, label, txt in calls_claim_problems(t):
            hits += 1; err(f"{rel}:{t.count(chr(10), 0, off) + 1} {label}: {txt!r}")
        if f.suffix == ".html":
            import claim_footnote as cf
            if cf.needs(rel, t) and cf.claim("footnote") not in t:
                hits += 1; err(f"{rel}: shows the starred calls-answered proof line without its small-print footnote (run python3 scripts/claim_footnote.py)")
    print(f"check_seo calls claim: {len(files)} files scanned, {hits} problems (including the proof-line footnote)")

def calls_claim_selftest():
    must_flag = ["100% of calls answered within 30 seconds", "LSA Command answers 100% of calls within 30 seconds.", "100% of calls are answered within 30 seconds", "100% of your clients' Google LSA calls answered within 30 seconds",
                 "100% of client calls answered", "get 100% of their clients\u2019 Google Local Services Ads calls answered within 30 seconds", "answers 100% of calls", "Lock in 100% call answering within 30 seconds", "100% calls answered within 30 seconds",
                 "Every call answered within 30 seconds", "With every call answered within 30 seconds", "Every Google LSA call is answered within 30 seconds", "LSA Command answers every call within 30 seconds", "answering every call within 30 seconds",
                 "<strong>100% of LSA calls answered within 30 seconds</strong>", "100% of incoming calls answered", "answers 100% of incoming calls",
                 "95%+ of calls answered within 30 seconds", "LSA Command answers 95%+ of calls within 30 seconds.", "95% + of calls answered", "98% of calls answered within 30 seconds",
                 "LSA Command answers 98% of calls within 30 seconds", "97.7% of calls answered within 30 seconds.", "LSA Command answers 97.7% of calls within 30 seconds, 24/7."]
    must_pass = ["97.7% of calls answered within 30 seconds when AI answers first*", "LSA Command answers 97.7% of calls within 30 seconds when AI answers first*, 24/7.",
                 "97.7% of your clients' Google LSA calls answered within 30 seconds when AI answers first*", "24/7 AI answering, even when your team can't pick up.",
                 "Response rate dipped in February before reaching 97.6% in March and 100% in April.", "calls answered within 30 seconds went from 40% to 100%", "leads answered within 30 seconds went from 28% to 100% (December 2025 to April 2026)", "then 98% in March and 100% in April.",
                 "Rate 100% of leads within 30 days", ".results .compare-table{width:100%;border-collapse:collapse}", "Start at 100% if missed calls roll to voicemail during business hours.", "Break 100% of calls into three page-one buckets",
                 "Answer every call fast", "Why answering every call matters", "we built LSA Command to answer every call and reply to message leads", "From 18% to 100% of LSA leads answered within 30 seconds", "100% satisfaction or your money back",
                 '<a href="https://www.youtube.com/watch?v=abc&amp;t=6s">Every LSA call answered within 30 seconds</a>']
    bad = [f"calls claim check missed {t!r}" for t in must_flag if not calls_claim_problems(t)]
    bad += [f"calls claim check wrongly flagged {t!r}: {calls_claim_problems(t)[0][1]}" for t in must_pass if calls_claim_problems(t)]
    return bad

def selftest():
    """python3 scripts/check_seo.py --selftest : the Dec 9, 2026 call flow bans catch the retired wording and leave legitimate wording alone."""
    must_flag = ["<p><em>(Keep existing video-still image here with verified <code>alt</code> text from Edit 7 below.)</em></p>", "Year-end agency offer: get 5 client locations live", "Call rings client's team, then no pickup, AI answers", "Set a call timeout of 10 seconds", "Redirect to AI when no one answers", "No answer? The AI agent picks up",
                 "calls forwarded to the AI after 25 seconds", "overflow to the answering service after about 10 seconds", "a 15 second timeout before the AI answers", "the call rings the team first", "calls are forwarded to the AI after 20 seconds", "Under-30-second answer rate", "Calls answered under 30 seconds", "100% answered under 30 seconds", "Under 30s response", "answered in under 30 seconds", "Sub-30-second answers", "&lt;30s", "Set by the bot", "the LSA Command bot fills out the Lead Summary", "calls forwarded to the AI after 30 seconds", "Google may charge a missed call, and calls are forwarded to the AI after 20 seconds"]
    must_pass = ["Google can charge a missed call when the caller stays on the line more than 20 seconds.", "97.7% of calls are answered within 30 seconds when AI answers first*.",
                 "The call rings out to voicemail. Inside business hours, after 20 seconds, it can be charged.", "The call is answered by the client's team or by the AI.",
                 "AI messaging responds instantly to message leads.", "Calls are forwarded to your office number.",
                 "A call forwarded to voicemail after 20 seconds can still be charged as a lead.", "If the call rings out for more than 20 seconds Google may bill it.",
                 "If a forwarded call goes to voicemail after 20 seconds, Google can charge it.", "One agency says messages get a reply in under 30 seconds.", "Bates Media describes its protocol: messages get a reply in under 30 seconds.", "Google's examples are a bot, a silent call or a scam.", "The lead status shows Disputed or Credited in Google's own list of statuses."]
    pats = [(re.compile(rx, re.I), lab) for rx, lab in RETIRED_CLAIMS]
    hit = lambda t: any(not (lab.startswith("made-up timeout") and charge_rule_20s(t, m)) for p, lab in pats for m in p.finditer(t))
    bad = [t for t in must_flag if not hit(t)] + [t for t in must_pass if hit(t)]
    bad += image_selftest()
    bad += price_selftest()
    bad += calls_claim_selftest()
    bad += video_selftest()
    bad += slot_selftest()
    bad += template_selftest()
    print("check_seo selftest:", "ok" if not bad else "FAILED: " + "; ".join(bad)); sys.exit(1 if bad else 0)

def image_selftest():
    """Each case is (image text, label that must fire, or None when the text must pass). Cases are written out by hand, not derived from the patterns."""
    sq = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
    cases = [("Automated Disputes Log", "dispute dashboard item (retired)"), ("Disputes approved as credits", "dispute dashboard item (retired)"),
             ("Leads Missed calls Converted Disputed", "dispute dashboard item (retired)"), ("Monthly Performance Report", "monthly performance report (retired daily and monthly summaries)"),
             ("New reviews", "new reviews dashboard tile (review features retired; Ryan asked for this phrase to be banned)"),
             ("Call Timeout", "call timeout / redirect to AI settings wording"), ("Redirect to AI", "call timeout / redirect to AI settings wording"),
             ("No pickup, AI answers", "call timeout / redirect to AI settings wording"),
             ("Call rings client's team", "team rings first wording"), ("Forward after 10 seconds", "forward or overflow after N seconds"), ("Overflow after 30 seconds", "forward or overflow after N seconds"), ("Call forwarded to the voicemail after 20 seconds", None), ("10 second timeout", "made-up timeout in seconds"), ("Timeout of 10", "made-up timeout in seconds"),
             ("0 s 10 s 15 s 20 s 30 s AI answers", "answer-time axis with a 15 second marker"), ("Robocalls blocked", None),
             ("Answered < 30 s", "under 30 seconds (write within 30 seconds)"), ("Under 30 seconds", "under 30 seconds (write within 30 seconds)"), ("Sub-30s response", "under 30 seconds (write within 30 seconds)"),
             ("Set by the bot", "bot wording (say LSA Command)"), ("The bot reads the transcript", "bot wording (say LSA Command)"), ("Booked call? The bot fills out the lead", "bot wording (say LSA Command)"),
             ("Monthly Perforn Report", "daily or monthly summary or report (retired)"), ("Monthly Performance Summary", "daily or monthly summary or report (retired)"), ("Daily AI Report", "daily or monthly summary or report (retired)"),
             ("Auto Request Reviews", None), ("Review requests after the job help the business rank higher in LSA", None), ("https://search.google.com/local/writereview? Click the link above and copy/paste this review:", "review requests (retired)"), ("Lead dispute helper", "dispute help (retired)"), ("3 disputes filed with transcript evidence", "dispute help (retired)"),
             ("The client's team gets the first 10 to 15 seconds", "team rings first wording"), ("Their team has the first chance to pick up.", "team rings first wording"),
             ("Team answers? YES NO", "team rings first wording"), ("If no one answers, the AI answers", "team rings first wording"),
             ("The call is answered by the client's team or by the AI.", None), ("No LSA lead call goes unanswered", None),
             ("Answered within 30s", None), ("Set by LSA Command", None), ("At the bottom of the list", None), ("Weekly lead summary", None), ("Google rating", None), ("Disputing LSA leads: what still works", None),
             ("$175 per month per client", "$175 price (the price is $200 per month per client)"), ("$175/month per client. Voice AI included", "$175 price (the price is $200 per month per client)"), ("Your software cost: $175/month", "$175 price (the price is $200 per month per client)"), ("$200 per month per location", "$200 priced per location (say per client)"), ("$200 per month per client", None), ("1 client $200", None), ("5 clients $1,000", None), ("10 clients $2,000", None), ("$1,175 per month", None), ("An agency with 175 clients", None), ("175 locations", None), ("Within 30 seconds", None), ("Google can charge after 20 seconds", None), ("Weekly lead summary", None), ("Booked", None),
             ("Notes and notifications", None), ("Calls answered within 30 seconds 0 s 10 s 20 s 30 s", None)]
    bad = []
    for text, want in cases:
        hits = {lab for rx, lab in IMAGE_SQUASHED_ALWAYS_BLOCK if re.search(rx, sq(text))}
        if (want is None and hits) or (want is not None and want not in hits): bad.append(f"{text!r}: expected {want}, got {sorted(hits)}")
    return bad

if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest()
    if "--live" in sys.argv: live([a for a in sys.argv[sys.argv.index("--live") + 1:]])
    else: repo(); structured_data(); retired_claims(); price_check(); calls_claim_check(); image_text(); page_guards(); scheduled_videos(); schedule_slots(); template_guards()
    sys.exit(1 if errs else 0)
