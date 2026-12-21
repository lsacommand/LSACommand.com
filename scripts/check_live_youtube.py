#!/usr/bin/env python3
"""Fail if a live page embeds a YouTube video whose oEmbed is not HTTP 200.

Skips _scheduled/ so a post can sit with a still-private video until publish day.
Network errors, timeouts, and 429/5xx are printed as warnings and do not fail
the check. HTTP 401, 403, and 404 (private or unavailable) fail the run, except
during a narrow grace: if the page's publish time (article:published_time or
JSON-LD datePublished, which matches schedule.json publish_at) is no more than
90 minutes before or after now, a private oEmbed is a warning, not a failure.
That covers a post that goes live a few minutes either side of 11:30 AM ET
while YouTube still has the video private until the scheduled public time.
Once 90 minutes have passed after publish time, a private embed fails again.

This script is used by the SEO check and the publish watchdog. It is not called
by scripts/scheduled_publish.py; the publisher must not hold a post over an
oEmbed check.

Run from the repo root. Exit 0 when every live embed is 200, was skipped for a
network error, or is inside the publish grace window; exit 1 when any embed is
private or unavailable outside that window.
"""
import json
import re
import ssl
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path.cwd()
SKIP_DIRS = {".git", "_scheduled", "node_modules", "p"}
ID_RE = re.compile(
    r"(?:youtube(?:-nocookie)?\.com/(?:embed/|shorts/|watch\?v=)|youtu\.be/|data-(?:video|youtube)-id=\")([A-Za-z0-9_-]{11})"
)
OEMBED = "https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={id}&format=json"
UA = "LSACommand-seo-check/1.0 (+https://lsacommand.com/)"
TIMEOUT = 20
# Private or deleted. Anything else (429, 5xx, transport errors) is a warning.
FAIL_STATUSES = {401, 403, 404}
GRACE = timedelta(minutes=90)
ET = ZoneInfo("America/New_York")
PUBLISHED_RE = re.compile(
    r'property="article:published_time"\s+content="([^"]+)"|"datePublished"\s*:\s*"([^"]+)"'
)


def live_html_files():
    files = []
    for p in ROOT.rglob("*.html"):
        if SKIP_DIRS & set(p.parts):
            continue
        # Shareable /p/<token>/... previews are noindex copies; skip so a still-private
        # video in JSON-LD or a leftover URL cannot fail the live YouTube check.
        files.append(p)
    return files


def publish_time(html):
    """Return the page's publish timestamp, or None if it has no dated timezone."""
    m = PUBLISHED_RE.search(html)
    if not m:
        return None
    raw = m.group(1) or m.group(2)
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ET)
    return dt


def in_publish_grace(published, now):
    """True when now is within 90 minutes of the page's publish time.

    A negative delta (now still before publish_at) covers backup crons that can
    publish a few minutes early. A positive delta covers YouTube flipping the
    video to public at publish_at a few minutes late. After 90 minutes past
    publish_at, return False so a still-private embed fails.
    """
    if published is None:
        return False
    return abs(now - published) <= GRACE


def embeds():
    found = []
    seen = set()
    for p in live_html_files():
        text = p.read_text(errors="replace")
        rel = p.as_posix()
        pub = publish_time(text)
        for vid in dict.fromkeys(ID_RE.findall(text)):
            key = (rel, vid)
            if key in seen:
                continue
            seen.add(key)
            found.append({"page": rel, "id": vid, "publish_at": pub})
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


def _iso(dt):
    return None if dt is None else dt.isoformat()



def missing_body_players():
    """Return live pages that declare a YouTube VideoObject but have no visible player in <body>."""
    missing = []
    for p in live_html_files():
        text = p.read_text(errors="replace")
        if '"VideoObject"' not in text:
            continue
        # Only check VideoObjects pointing at YouTube
        if not re.search(r'"embedUrl"\s*:\s*"https://www\.youtube(?:-nocookie)?\.com/embed/[A-Za-z0-9_-]{11}"', text):
            continue
        body = text.split("<body", 1)[1] if "<body" in text else text
        has_player = (
            bool(re.search(r'<iframe[^>]+youtube', body, re.I))
            or 'class="yt-facade"' in body
            or bool(re.search(r'data-youtube-id="[A-Za-z0-9_-]{11}"', body))
        )
        if not has_player:
            missing.append(p.as_posix())
    return missing


def main(now=None):
    if now is None:
        now = datetime.now(ET)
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
        elif status in FAIL_STATUSES and in_publish_grace(it["publish_at"], now):
            it = dict(it, grace=True)
            warned.append(it)
        elif status in FAIL_STATUSES:
            failed.append(it)
        else:
            warned.append(it)
    if "--json" in sys.argv:
        def public(it):
            out = {k: v for k, v in it.items() if k != "publish_at"}
            out["publish_at"] = _iso(it.get("publish_at"))
            return out
        print(json.dumps({"ok": ok, "failed": [public(x) for x in failed], "warned": [public(x) for x in warned]}, indent=2))
    else:
        print(f"check_live_youtube: {ok} live embed(s) returned oEmbed 200")
        for it in warned:
            if it["error"]:
                print(f"  WARN  /{it['page']}  id={it['id']}  network error ({it['error']})")
            elif it.get("grace"):
                print(f"  WARN  /{it['page']}  id={it['id']}  oEmbed HTTP {it['status']} (publish grace, within 90 minutes of {it['publish_at'].isoformat()})")
            else:
                print(f"  WARN  /{it['page']}  id={it['id']}  oEmbed HTTP {it['status']} (not treated as private)")
        if failed:
            print(f"check_live_youtube: {len(failed)} live embed(s) are private or unavailable:")
            for it in failed:
                print(f"  /{it['page']}  id={it['id']}  oEmbed HTTP {it['status']}")
        else:
            print("check_live_youtube: no live page embeds a private or unavailable YouTube video")
    missing_players = missing_body_players()
    if missing_players:
        print(f"check_live_youtube: {len(missing_players)} live page(s) have a YouTube VideoObject with no visible player in <body>:")
        for mp in missing_players:
            print(f"  /{mp}")
    return 1 if (failed or missing_players) else 0


if __name__ == "__main__":
    sys.exit(main())
