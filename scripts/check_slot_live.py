#!/usr/bin/env python3
"""Slot check that does NOT depend on GitHub's scheduler. Run it from anywhere (a Grok Bot routine, a laptop, cron).
Standard library only, no secrets: the repo and the site are public.

What it checks (exit 1 and a loud OVERDUE / DOWN line on any failure):
  1. OVERDUE: a post in _scheduled/schedule.json on main is past publish_at, is not held (hold key, year 2099,
     VIDEO_ID_PENDING) and is still unpublished. A post held only by CREDIT_DOLLARS_PENDING is reported as HELD. This is the Dec 7, 2026 failure: GitHub never fired either
     the Scheduled publish cron or the Publish watchdog cron, so a due post sat in _scheduled/ and 404ed.
  2. DOWN: every blog post listed in the live sitemap must return HTTP 200, be listed on /blog/, and a post whose
     publish_at has passed must be live (200) at its public URL.
Fix when OVERDUE: run the Scheduled publish workflow by hand (workflow_dispatch on main), or
  gh workflow run scheduled-publish.yml --ref main
then re-run this script after the deploy (about 90 seconds).
Usage: python3 scripts/check_slot_live.py [--json] [--now ISO_TIME]"""
import json, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

RAW = "https://raw.githubusercontent.com/lsacommand/LSACommand.com/main/"
SITE = "https://lsacommand.com"
NOW = datetime.now(ZoneInfo("America/New_York"))
if "--now" in sys.argv: NOW = datetime.fromisoformat(sys.argv[sys.argv.index("--now") + 1])

def get(url, method="GET"):
    req = urllib.request.Request(url, method=method, headers={"User-Agent": "lsa-slot-check/1.0", "Cache-Control": "no-cache"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, (r.read().decode("utf-8", "replace") if method == "GET" else "")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:
        return 0, str(e)

def main():
    problems = []
    st, body = get(RAW + "_scheduled/schedule.json")
    if st != 200:
        problems.append(f"DOWN cannot read _scheduled/schedule.json from GitHub (HTTP {st})"); items = []
    else:
        items = json.loads(body)
    for it in items:
        due = datetime.fromisoformat(it["publish_at"])
        if due.year >= 2099 or due > NOW or it.get("hold"): continue
        st, html = get(RAW + it["from"] + "/index.html")
        if st == 200 and "VIDEO_ID_PENDING" in html: continue
        if st == 200 and any(m in html for m in ("CREDIT_DOLLARS_PENDING", "[CREDIT_DOLLARS", "CREDIT_CPL_PENDING", "[CREDIT_CPL_", "[CREDIT_PERBIZ_", "CAP_SPLIT_PENDING")):  # data hold: say so, it is waiting on a number, not on GitHub
            problems.append(f"HELD {it['to']} was due {it['publish_at']} but still has a data hold (CREDIT_DOLLARS_PENDING, CREDIT_CPL_PENDING or CAP_SPLIT_PENDING). Clear it as described in _scheduled/CREDIT-DOLLARS-README.md, then run the Scheduled publish workflow."); continue
        slug = it["to"].strip("/").split("/")[-1]
        code = get(f"{SITE}/blog/{slug}/", "HEAD")[0]
        problems.append(f"OVERDUE {slug} was due {it['publish_at']} and is still in _scheduled/ (live URL status {code}). Run the Scheduled publish workflow on main now.")
    st, sm = get(SITE + "/sitemap.xml")
    if st != 200:
        problems.append(f"DOWN sitemap.xml returned HTTP {st}")
    else:
        posts = sorted(set(re.findall(r"<loc>(https://lsacommand\.com/blog/[^/<]+/)</loc>", sm)))
        st2, blog = get(SITE + "/blog/")
        if st2 != 200: problems.append(f"DOWN /blog/ returned HTTP {st2}")
        with ThreadPoolExecutor(8) as ex:
            codes = list(ex.map(lambda u: get(u, "HEAD")[0], posts))
        for u, c in zip(posts, codes):
            if c != 200: problems.append(f"DOWN {u} returned HTTP {c}")
            elif st2 == 200 and u.replace(SITE, "") not in blog: problems.append(f"DOWN {u} is not linked from /blog/")
        print(f"checked {len(posts)} sitemap posts, {len(items)} scheduled, now {NOW.isoformat(timespec='minutes')}")
    if "--json" in sys.argv: print(json.dumps(problems, indent=2))
    elif problems:
        print(f"SLOT CHECK FAILED ({len(problems)}):"); [print("  " + p) for p in problems]
    else: print("slot check ok: nothing overdue, every post in the sitemap is 200 and linked from /blog/")
    return 1 if problems else 0

if __name__ == "__main__": sys.exit(main())
