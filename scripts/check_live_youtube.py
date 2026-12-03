#!/usr/bin/env python3
"""Fail if a live page embeds a YouTube video whose oEmbed is not HTTP 200.

Skips _scheduled/ so a post can sit with a still-private video until publish day.
Network errors, timeouts, and 429/5xx are printed as warnings and do not fail
the check. HTTP 401, 403, and 404 (private or unavailable) fail the run.

Run from the repo root. Exit 0 when every live embed is 200 or was skipped for
a network error; exit 1 when any embed is private or unavailable.

Used by the SEO check (fails loudly on push) and the publish watchdog.
"""
import json
import re
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path.cwd()
SKIP_DIRS = {".git", "_scheduled", "node_modules"}
ID_RE = re.compile(
    r"(?:youtube(?:-nocookie)?\.com/(?:embed/|watch\?v=)|youtu\.be/|data-(?:video|youtube)-id=\")([A-Za-z0-9_-]{11})"
)
OEMBED = "https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={id}&format=json"
UA = "LSACommand-seo-check/1.0 (+https://lsacommand.com/)"
TIMEOUT = 20
# Private or deleted. Anything else (429, 5xx, transport errors) is a warning.
FAIL_STATUSES = {401, 403, 404}


def live_html_files():
    files = []
    for p in ROOT.rglob("*.html"):
        if SKIP_DIRS & set(p.parts):
            continue
        files.append(p)
    return files


def embeds():
    found = []
    seen = set()
    for p in live_html_files():
        text = p.read_text(errors="replace")
        rel = p.as_posix()
        for vid in dict.fromkeys(ID_RE.findall(text)):
            key = (rel, vid)
            if key in seen:
                continue
            seen.add(key)
            found.append({"page": rel, "id": vid})
    return found


def oembed_status(vid):
    url = OEMBED.format(id=vid)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=ctx) as resp:
            return resp.status, None
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


def main():
    items = embeds()
    if not items:
        print("check_live_youtube: no YouTube embeds on live pages")
        return 0
    failed = []
    warned = []
    ok = 0
    # Deduplicate network calls by video id, then apply the result to every page.
    by_id = {}
    for it in items:
        if it["id"] not in by_id:
            by_id[it["id"]] = oembed_status(it["id"])
        status, err = by_id[it["id"]]
        it = dict(it, status=status, error=err)
        if err is not None:
            warned.append(it)
        elif status == 200:
            ok += 1
        elif status in FAIL_STATUSES:
            failed.append(it)
        else:
            warned.append(it)
    if "--json" in sys.argv:
        print(json.dumps({"ok": ok, "failed": failed, "warned": warned}, indent=2))
    else:
        print(f"check_live_youtube: {ok} live embed(s) returned oEmbed 200")
        for it in warned:
            if it["error"]:
                print(f"  WARN  /{it['page']}  id={it['id']}  network error ({it['error']})")
            else:
                print(f"  WARN  /{it['page']}  id={it['id']}  oEmbed HTTP {it['status']} (not treated as private)")
        if failed:
            print(f"check_live_youtube: {len(failed)} live embed(s) are private or unavailable:")
            for it in failed:
                print(f"  /{it['page']}  id={it['id']}  oEmbed HTTP {it['status']}")
        else:
            print("check_live_youtube: no live page embeds a private or unavailable YouTube video")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
