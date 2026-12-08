#!/usr/bin/env python3
"""Clear the CAP_SPLIT_PENDING hold on the Google LSA credit approval rate study (two held sections:
"Google reviewed 10,630 credit requests and approved 14.8%" and "About 108 credit requests per account in this sample").

  python3 scripts/clear_cap_split.py --confirmed   # the data team confirmed: keep both sections, remove the hold markers and preview label
  python3 scripts/clear_cap_split.py --drop        # not confirmed: delete both sections and their table of contents entries

Run from the repo root, then re-run the 10/10 review, python3 scripts/check_seo.py, and push."""
import argparse, re, sys
from pathlib import Path
SLUG = "google-local-services-ads-credit-approval-rate"; TOK = "c6fpBxUtVthioHXUVhfejLDz"
FILES = [Path("_scheduled") / SLUG / "index.html", Path("p") / TOK / SLUG / "index.html"]
BLOCK = re.compile(r"[ \t]*<!-- CAP_SPLIT_PENDING begin:.*?-->\n(.*?)[ \t]*<!-- CAP_SPLIT_PENDING end -->\n?", re.S)
def main():
    ap = argparse.ArgumentParser(); g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--confirmed", action="store_true"); g.add_argument("--drop", action="store_true"); a = ap.parse_args()
    for f in FILES:
        t = f.read_text(); assert BLOCK.search(t), f"no CAP_SPLIT_PENDING block in {f}"
        if a.confirmed: t = BLOCK.sub(lambda m: re.sub(r'[ \t]*<p class="disclosure"><strong>Held section:</strong>[^\n]*\n', "", m.group(1)), t)
        else:
            t = BLOCK.sub("", t)
            for h in ("cap-split", "cap-why"): t = re.sub(r'<li><a href="#%s">[^<]*</a></li>\n?' % h, "", t)
        if "CAP_SPLIT_PENDING" in t: sys.exit(f"marker left in {f}")
        f.write_text(t)
    print("cleared (%s). Next: 10/10 review, python3 scripts/check_seo.py, push." % ("kept" if a.confirmed else "dropped"))
if __name__ == "__main__": main()
