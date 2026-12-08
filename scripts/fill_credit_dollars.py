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
Then re-run the 10/10 review, python3 scripts/check_seo.py, and push."""
import argparse, json, re, sys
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
    print("filled. Next: 10/10 review, python3 scripts/check_seo.py, push.")

if __name__ == "__main__": main()
