#!/usr/bin/env python3
"""Build the static Tailwind CSS that replaced the Tailwind CDN script (Dec 14, 2026 speed work).

  python3 scripts/build_css.py          rebuild every group (needs node; runs npx tailwindcss@3.4.17)
  python3 scripts/build_css.py --check  exit 1 if a built file is stale (also run by check_seo.py --offline)

Each built file starts with a hash of its inputs (the class="" tokens on its pages plus its config),
so a page edit that adds a new Tailwind class without a rebuild is caught before it ships.
"""
import hashlib, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TW = "tailwindcss@3.4.17"
GROUPS = {
    "home": {"pages": ["index.html"], "config": "scripts/css/tailwind.home.config.js", "out": "assets/css/tailwind-home.css"},
    "legal": {"pages": ["privacy-policy.html", "terms-of-service.html", "gdpr.html", "hipaa-compliance.html", "cookie-policy.html", "support.html"],
              "config": "scripts/css/tailwind.legal.config.js", "out": "assets/css/tailwind-legal.css"},
}
SRC = "scripts/css/tailwind.src.css"
HEAD = re.compile(r"^/\* tailwind build inputs ([0-9a-f]{16}) \*/")

def inputs_hash(name):
    g = GROUPS[name]; toks = set()
    for p in g["pages"]:
        for cls in re.findall(r'\bclass="([^"]*)"', (ROOT/p).read_text(encoding="utf-8")): toks.update(cls.split())
    h = hashlib.sha256(("\n".join(sorted(toks)) + "\n--\n" + (ROOT/g["config"]).read_text() + (ROOT/SRC).read_text()).encode())
    return h.hexdigest()[:16]

def problems():
    out = []
    for name, g in GROUPS.items():
        f = ROOT/g["out"]
        if not f.exists(): out.append(f"{g['out']} is missing; run python3 scripts/build_css.py"); continue
        m = HEAD.match(f.read_text(encoding="utf-8"))
        if not m or m.group(1) != inputs_hash(name):
            out.append(f"{g['out']} is stale: Tailwind classes or config changed on {', '.join(g['pages'])}; run python3 scripts/build_css.py")
    return out

def build():
    for name, g in GROUPS.items():
        subprocess.run(["npx", "-y", TW, "-c", g["config"], "-i", SRC, "-o", g["out"], "--minify"], cwd=ROOT, check=True)
        f = ROOT/g["out"]; f.write_text(f"/* tailwind build inputs {inputs_hash(name)} */\n" + f.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"built {g['out']} ({f.stat().st_size} bytes)")

if __name__ == "__main__":
    if "--check" in sys.argv:
        p = problems(); [print("FAIL", x) for x in p]; sys.exit(1 if p else 0)
    build()
