#!/usr/bin/env python3
"""Fail if a publishable scheduled post is past publish_at and still in _scheduled/.

A post is skipped (not a failure) when it is intentionally held: it has a "hold" key,
its publish_at year is 2099, or its HTML still contains a hold marker (VIDEO_ID_PENDING, CREDIT_DOLLARS_PENDING).

Run from the repo root. Exit 0 when none are overdue; exit 1 and print each overdue
slug otherwise. Used by the SEO check (fails loudly on push) and the publish watchdog.
"""
import json, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path.cwd()
SCHED = ROOT / "_scheduled" / "schedule.json"
NOW = datetime.now(ZoneInfo("America/New_York"))
if len(sys.argv) > 1 and sys.argv[1] not in ("--json",):
    NOW = datetime.fromisoformat(sys.argv[1])

def overdue_items():
    if not SCHED.exists():
        return []
    items = json.loads(SCHED.read_text())
    found = []
    for it in items:
        due = datetime.fromisoformat(it["publish_at"])
        if due.year >= 2099 or due > NOW or it.get("hold"):
            continue
        src = ROOT / it["from"]
        html = src / "index.html"
        if html.exists() and any(m in html.read_text() for m in ("VIDEO_ID_PENDING", "CREDIT_DOLLARS_PENDING", "[CREDIT_DOLLARS", "CREDIT_CPL_PENDING", "[CREDIT_CPL_", "[CREDIT_PERBIZ_", "CAP_SPLIT_PENDING")):
            continue
        reason = "folder missing" if not src.exists() else "still in _scheduled/ after publish_at"
        found.append({
            "slug": it["to"].strip("/").split("/")[-1],
            "from": it["from"],
            "publish_at": it["publish_at"],
            "reason": reason,
        })
    return found

def main():
    found = overdue_items()
    if "--json" in sys.argv:
        print(json.dumps(found, indent=2))
    elif not found:
        print("check_overdue_scheduled: no publishable post is past its publish_at")
    else:
        print(f"check_overdue_scheduled: {len(found)} overdue publishable post(s):")
        for it in found:
            print(f"  {it['from']}  publish_at={it['publish_at']}  ({it['reason']})")
    return 1 if found else 0

if __name__ == "__main__":
    sys.exit(main())
