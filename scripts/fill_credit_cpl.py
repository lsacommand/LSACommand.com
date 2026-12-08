#!/usr/bin/env python3
"""Fill the per-business dollars (credited back per account per year) in the Google LSA credit approval rate study.

One command, one CSV of average cost per lead by trade and by call type (due from the data team December 10, 2026):
  python3 scripts/fill_credit_cpl.py cost-per-lead.csv            # fills both copies, clears CREDIT_CPL_PENDING
  python3 scripts/fill_credit_cpl.py cost-per-lead.csv --check    # print the computed table, change nothing

CSV columns: type,name,cost_per_lead   (type is trade or call_type; template: _scheduled/credit-cpl-template.csv)
  trade,Roofer,48.20
  call_type,Phone call,52.10
All 19 trades and both call types are required. Blank or non-numeric costs stop the script. "$" and "," are ignored.

Math (per account, over the 365 days ending December 8, 2026):
  credited back per account = approved credits / accounts for that row * average cost per lead
  all trades row            = (phone call approved * phone call cost + message approved * message cost) / 129 accounts
  its average cost per lead = that total / 1,570 approved credits
Fills these tokens in _scheduled/<post>/index.html and the /p/ preview: [CREDIT_CPL_<trade>], [CREDIT_PERBIZ_<trade>],
[CREDIT_CPL_ALL], [CREDIT_PERBIZ_ALL], [CREDIT_PERBIZ_ALL_NUM], [CREDIT_PERBIZ_MIN|MAX] and their _TRADE names (trades with 100+ requests).
Then re-run the 10/10 review, python3 scripts/check_seo.py, and push."""
import argparse, csv, json, re, sys
from pathlib import Path

SLUG = "google-local-services-ads-credit-approval-rate"; TOK = "c6fpBxUtVthioHXUVhfejLDz"
DIRS = [Path("_scheduled") / SLUG, Path("p") / TOK / SLUG]
# name, credit requests, approved, accounts (the data team's Dec 8, 2026 safe-to-publish table)
TRADES = [("Estate lawyer",3675,313,12),("Family lawyer",1259,159,4),("Pool contractor",1116,86,18),("Real estate agent",1088,174,6),
 ("Immigration lawyer",704,103,5),("Personal injury lawyer",425,58,8),("Plumber",393,44,6),("HVAC",308,44,4),("Tree service",283,49,6),
 ("Roofer",272,53,5),("Pest control",218,66,5),("Cleaning service",129,19,4),("Foundation pro",92,17,4),("Painter",62,12,4),
 ("Landscaper",59,23,6),("Siding pro",59,12,3),("General contractor",52,3,4),("Storage",44,3,4),("Kitchen remodeling",10,0,4)]
CALLTYPES = [("Phone call",12361,1310,129),("Message",1603,260,85)]
ALL_APP, ALL_ACC = 1570, 129
slug = lambda n: re.sub(r"[^a-z0-9]+", "_", n.lower()).strip("_")
usd0 = lambda v: f"${round(v):,}"; usd2 = lambda v: f"${v:,.2f}"

def load(path):
    cpl = {}
    for row in csv.DictReader(open(path, newline="")):
        k = (row["type"].strip().lower(), slug(row["name"])); v = re.sub(r"[$,\s]", "", row["cost_per_lead"] or "")
        try: cpl[k] = float(v)
        except ValueError: sys.exit(f"cost_per_lead for {row['type']} / {row['name']} is blank or not a number: {row['cost_per_lead']!r}")
        if cpl[k] <= 0: sys.exit(f"cost_per_lead for {row['name']} must be above zero")
    need = [("trade", slug(n)) for n, *_ in TRADES] + [("call_type", slug(n)) for n, *_ in CALLTYPES]
    miss = [f"{t}:{n}" for t, n in need if (t, n) not in cpl]
    if miss: sys.exit("CSV is missing: " + ", ".join(miss))
    return cpl

def compute(cpl):
    T = {}; rows = []
    for n, r, a, ac in TRADES:
        c = cpl[("trade", slug(n))]; per = a / ac * c; rows.append((n, r, per))
        T[f"[CREDIT_CPL_{slug(n)}]"] = usd2(c); T[f"[CREDIT_PERBIZ_{slug(n)}]"] = usd0(per)
    tot = 0
    for n, r, a, ac in CALLTYPES:
        c = cpl[("call_type", slug(n))]; per = a / ac * c; tot += a * c
        T[f"[CREDIT_CPL_{slug(n)}]"] = usd2(c); T[f"[CREDIT_PERBIZ_{slug(n)}]"] = usd0(per)
    cpl_all = round(tot / ALL_APP, 2); per_all = ALL_APP / ALL_ACC * cpl_all  # use the displayed (cents) cost so readers can check the table
    T["[CREDIT_CPL_ALL]"] = usd2(cpl_all); T["[CREDIT_PERBIZ_ALL]"] = usd0(per_all); T["[CREDIT_PERBIZ_ALL_NUM]"] = str(round(per_all))
    big = [x for x in rows if x[1] >= 100]; lo = min(big, key=lambda x: x[2]); hi = max(big, key=lambda x: x[2])
    T["[CREDIT_PERBIZ_MIN]"] = usd0(lo[2]); T["[CREDIT_PERBIZ_MIN_TRADE]"] = lo[0].lower() if lo[0] != "HVAC" else "HVAC"
    T["[CREDIT_PERBIZ_MAX]"] = usd0(hi[2]); T["[CREDIT_PERBIZ_MAX_TRADE]"] = hi[0].lower() if hi[0] != "HVAC" else "HVAC"
    return T, rows, tot

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("csv"); ap.add_argument("--check", action="store_true"); ap.add_argument("--total", type=int, help="the total dollars credited back (the headline figure); prints a cross-check against the per-account math"); a = ap.parse_args()
    T, rows, tot = compute(load(a.csv))
    print(f"all trades: {T['[CREDIT_PERBIZ_ALL]']} per account (avg cost per lead {T['[CREDIT_CPL_ALL]']}); range {T['[CREDIT_PERBIZ_MIN]']} ({T['[CREDIT_PERBIZ_MIN_TRADE]']}) to {T['[CREDIT_PERBIZ_MAX]']} ({T['[CREDIT_PERBIZ_MAX_TRADE]']})")
    if a.total:
        implied = tot; diff = (implied - a.total) / a.total * 100
        print(f"cross-check: cost per lead x approved credits = {usd0(implied)} vs headline {usd0(a.total)} ({diff:+.1f}%). A gap above about 10% means the cost per lead and the dollar total use different definitions: ask the data team before publishing.")
    for n, r, per in rows: print(f"  {n:24s} {usd0(per):>9s}{'  small sample' if r < 100 else ''}")
    if a.check: return
    left = []
    for d in DIRS:
        f = d / "index.html"; t = f.read_text()
        for k in sorted(T, key=len, reverse=True): t = t.replace(k, T[k])
        t = re.sub(r'<span class="pending-fill" data-token="(CREDIT_(?:CPL|PERBIZ)_[A-Za-z0-9_]+)">[^<]*</span>', lambda m: T["[" + m.group(1) + "]"], t)
        t = re.sub(r"<!-- CREDIT_CPL_PENDING:.*?-->\s*", "", t, flags=re.S)
        f.write_text(t)
        for blk in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S): json.loads(blk)
        if re.search(r"\[CREDIT_(CPL|PERBIZ)_|CREDIT_CPL_PENDING|pending-fill", t): left.append(str(f))
    if left: sys.exit("tokens or markers left in: " + ", ".join(left))
    print("filled both copies. Next: 10/10 review, python3 scripts/check_seo.py, push.")

if __name__ == "__main__": main()
