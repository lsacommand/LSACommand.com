#!/usr/bin/env python3
"""Inline the homepage's above-the-fold stylesheets so the first paint needs no extra CSS request (Dec 15, 2026 speed work).

index.html carries two <style data-inline="..."> blocks that must match the source files byte for byte:
  /mobile-nav.css               (shared mobile menu; the page still links the file, non-blocking, for check_seo and other tools)
  /assets/css/tailwind-home.css (built by scripts/build_css.py)
After rebuilding either file, run:  python3 scripts/inline_home_css.py --apply
check_seo.py runs the --check logic and fails if an inline block drifts from its file.
"""
import re, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = {"index.html": ["/mobile-nav.css", "/assets/css/tailwind-home.css"]}

def css_text(src):
    return (ROOT / src.lstrip("/")).read_text(encoding="utf-8").strip()

def block_re(src):
    return re.compile(r'(<style data-inline="' + re.escape(src) + r'">)(.*?)(</style>)', re.S)

def problems(page, html):
    out = []
    for src in PAGES.get(page, []):
        m = block_re(src).search(html)
        if not m:
            out.append(f"{page}: missing inline <style data-inline=\"{src}\"> block (run python3 scripts/inline_home_css.py --apply)")
        elif m.group(2).strip() != css_text(src):
            out.append(f"{page}: inline copy of {src} is out of date (run python3 scripts/inline_home_css.py --apply)")
    return out

def apply():
    changed = 0
    for page, srcs in PAGES.items():
        p = ROOT / page
        html = p.read_text(encoding="utf-8")
        new = html
        for src in srcs:
            css = css_text(src)
            if block_re(src).search(new):
                new = block_re(src).sub(lambda m: m.group(1) + "\n" + css + "\n" + m.group(3), new, count=1)
            else:
                print(f"{page}: no inline block for {src}; add <style data-inline=\"{src}\"></style> where the stylesheet belongs")
        if new != html:
            p.write_text(new, encoding="utf-8"); changed += 1
    print(f"updated {changed} page(s)")

def check():
    errs = []
    for page in PAGES:
        errs += problems(page, (ROOT / page).read_text(encoding="utf-8"))
    for e in errs: print("ERROR", e)
    return 1 if errs else 0

if __name__ == "__main__":
    if "--apply" in sys.argv: apply()
    else: sys.exit(check())
