#!/usr/bin/env python3
"""Loads scripts/site_claims.json, the one shared setting for the calls-answered claim that image generators bake into pixels.
Usage:  from site_claims import claim;  claim("proof") -> "97.7% of calls answered within 30 seconds when AI answers first*"
Keys: headline, headline_short, proof, proof_plain, footnote, og_footer (see the JSON and its _usage notes). Run python3 scripts/site_claims.py to print the live values.
Why (Dec 17, 2026): about 127 served images still showed the retired 100 percent claim in pixels after the text claim changed, because each image had
the wording hardcoded in a one-off script. Every generator now reads it from here, so a wording change is one edit plus one regen run."""
import json, sys
from pathlib import Path

PATH = Path(__file__).resolve().parent / "site_claims.json"

def claims():
    data = json.loads(PATH.read_text())
    return data["calls_answered"]

def claim(key="proof"):
    c = claims()
    if key not in c: raise KeyError(f"site_claims.json has no calls_answered.{key}; keys: {', '.join(sorted(c))}")
    return c[key]

if __name__ == "__main__":
    for k, v in claims().items(): print(f"{k}: {v}")
    if "--check" in sys.argv:
        sys.path.insert(0, str(PATH.parent)); import check_seo as cs
        bad = [(k, v) for k, v in claims().items() if cs.calls_claim_problems(v)]
        for k, v in bad: print(f"FAIL calls_answered.{k} uses retired wording: {v}")
        sys.exit(1 if bad else 0)
