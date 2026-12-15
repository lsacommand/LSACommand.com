#!/usr/bin/env python3
"""Adds (or checks) the shared mobile menu include on every served page that has a <header>.

  python3 scripts/mobile_nav.py            list pages missing the stylesheet or the script (exit 1 if any)
  python3 scripts/mobile_nav.py --apply    add whatever is missing right before </head> (safe to re-run)

The menu itself lives in /mobile-nav.css and /mobile-nav.js (one list of links for the whole site).
Run --apply after creating a new page type or copying a page from an old template, then commit.
scripts/check_seo.py fails when a served page with a <header> lacks either tag, so a page cannot ship without it.
"""
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS_TAG = '<link rel="stylesheet" href="/mobile-nav.css?v=2">'
JS_TAG = '<script src="/mobile-nav.js?v=2"></script>'
HEADER = re.compile(r"<header\b", re.I)
HAS_CSS = re.compile(r"""<link[^>]+href=["']/mobile-nav\.css(?:\?[^"']*)?["']""", re.I)
HAS_JS = re.compile(r"""<script[^>]+src=["']/mobile-nav\.js(?:\?[^"']*)?["']""", re.I)
COMMENT = re.compile(r"<!--.*?-->", re.S)

def pages():
    for p in sorted(ROOT.rglob("*.html")):
        if {".git", "node_modules", "scripts"} & set(p.relative_to(ROOT).parts):
            continue
        yield p

def missing(text):
    """Which of the two tags a page with a header still lacks (comments are ignored)."""
    clean = COMMENT.sub("", text)
    if not HEADER.search(clean):
        return []
    return [name for name, rx in (("css", HAS_CSS), ("js", HAS_JS)) if not rx.search(clean)]

def main():
    apply = "--apply" in sys.argv
    todo, skipped = [], []
    for p in pages():
        t = p.read_text(encoding="utf-8")
        need = missing(t)
        if not need:
            continue
        rel = p.relative_to(ROOT).as_posix()
        if apply:
            if len(re.findall(r"</head>", t, re.I)) != 1:
                skipped.append(rel); continue
            add = "".join("  " + tag + "\n" for name, tag in (("css", CSS_TAG), ("js", JS_TAG)) if name in need)
            p.write_text(re.sub(r"</head>", lambda m: add + m.group(0), t, count=1, flags=re.I), encoding="utf-8")
        todo.append((rel, need))
    print(("updated" if apply else "missing the mobile menu include:"), len(todo))
    if not apply:
        for rel, need in todo: print(" ", rel, "(" + ", ".join(need) + ")")
    for rel in skipped: print("SKIPPED (needs exactly one </head>):", rel)
    sys.exit(1 if skipped or (todo and not apply) else 0)

if __name__ == "__main__":
    main()
