# Credit approval study: clearing the publish holds

Post: `_scheduled/google-local-services-ads-credit-approval-rate/` (scheduled 2026-12-14 11:30 AM ET).
Preview: `/p/c6fpBxUtVthioHXUVhfejLDz/google-local-services-ads-credit-approval-rate/` (noindex, shows `$[pending]` where a figure is due).
The scheduler holds the post, and every live-page patch tied to it, while ANY marker below or any `[CREDIT_...]` token is in the HTML.
`scripts/check_seo.py` fails if a marker or token ever reaches a served page, and `scripts/check_slot_live.py` reports a HELD post after 11:30 AM Dec 14.
The data team's figures are due Dec 10, 2026. Run from the repo root. After each step: 10/10 review on the fixed rubric, `python3 scripts/check_seo.py`, then push.

| Marker | What it holds | Clear it with |
|---|---|---|
| `CREDIT_DOLLARS_PENDING` | The dollars-credited headline (title, H1, first paragraph, first key figure, meta, OG image, first FAQ, schema, blog card) | `python3 scripts/fill_credit_dollars.py <whole dollars>` |
| `CREDIT_CPL_PENDING` | The per-business section: average cost per lead and credited back per account, by trade and lead type, plus the key-figure, FAQ and schema lines that quote it | `python3 scripts/fill_credit_cpl.py cost-per-lead.csv [--total <headline dollars>]` |
| `CAP_SPLIT_PENDING` | Two sections: "Google reviewed 10,630 credit requests and approved 14.8%" and "About 108 credit requests per account in this sample" | `python3 scripts/clear_cap_split.py --confirmed` (keep) or `--drop` (remove both and their table of contents entries) |

## 1. Dollars credited back (CREDIT_DOLLARS_PENDING)

Dec 8, 2026: the data team's 10:02 AM email covers credit requests only (13,967 requests, 1,570 approved, 11.2%). The dollar figure is labelled as
**approved credit requests, not automatic credits**, unless the data team later says otherwise. That is the default definition text in the fill script:
"the dollar value of the 1,570 approved credit requests over the same 365 days. It covers approved credit requests only, not automatic credits."

    python3 scripts/fill_credit_dollars.py 184320                      # default definition
    python3 scripts/fill_credit_dollars.py 184320 --definition "..."   # only if the data team says the figure covers something else

The data team must confirm: (a) the total dollars, (b) that it is the sum for the 1,570 approved credit requests only (no automatic credits), (c) the same 365 days ending Dec 8, 2026.
If automatic credits are included, change `--definition` and edit the lede and first key figure ("on approved credit requests") by hand.

The script also renders the share image. It always needs Pillow (`pip install pillow`, whichever renderer is used) plus one SVG renderer: Google Chrome or Chromium on the PATH (used first), `rsvg-convert`, or `cairosvg` (`pip install cairosvg`). After the dollar fill it turns the filled `google-local-services-ads-credit-approval-rate-og.svg` into a 1200x630 PNG
(headless Chrome, then rsvg-convert, then cairosvg), writes it as `google-local-services-ads-credit-approval-rate-og.png.b64` (the sidecar `decode-b64.mjs` decodes at build),
points `og:image`, `twitter:image` and the schema image at the `.png`, and removes the `-og.svg`. It does this for the scheduled post and the `/p/` preview, so the post passes the
rule that a live page's social image must be a raster file (Facebook, LinkedIn and X do not render an SVG share image). To look at the PNG, decode the sidecar: `base64 -d _scheduled/google-local-services-ads-credit-approval-rate/google-local-services-ads-credit-approval-rate-og.png.b64 > /tmp/og.png` and open `/tmp/og.png`; this `_scheduled/` sidecar is the publishing artifact to inspect (the script writes the same file for any preview copy it finds) (macOS: `base64 -D -i "_scheduled/google-local-services-ads-credit-approval-rate/google-local-services-ads-credit-approval-rate-og.png.b64" -o /tmp/og.png`). Then refresh the image text record
(`/tmp/ocrenv/bin/python scripts/ocr_images.py`, setup is in that script's header), open the PNG once to confirm the dollar figure fits on the line, and run `python3 scripts/check_seo.py`.

## 2. Per-business dollars (CREDIT_CPL_PENDING)

The owner wants the study to lead with what an average business in each trade gets back in a year:
credited leads per business times average cost per lead. The table is built from the data team's Dec 8 file: accounts per trade, credit requests per account,
approved credits per account. Cost per lead (Dec 10) and the dollar cells are tokens.

Math (per account, over the 365 days ending Dec 8, 2026):
- per trade: `approved / accounts x average cost per lead for the trade`
- per lead type: `approved / accounts with that type x average cost per lead for that type` (phone call 1,310 over 129 accounts, message 260 over 85 accounts)
- all trades: `(1,310 x phone call cost + 260 x message cost) / 129 accounts`; its cost per lead is that total over 1,570 approved credits
- the range in the key figures uses trades with 100 or more credit requests; trades under 100 stay tagged small sample

CSV (template `_scheduled/credit-cpl-template.csv`, all 19 trades and both lead types required, `$` and `,` are ignored):

    type,name,cost_per_lead
    trade,Roofer,48.20
    call_type,Phone call,52.10

    python3 scripts/fill_credit_cpl.py cost-per-lead.csv --check --total <headline dollars>   # prints the table and a cross-check, changes nothing
    python3 scripts/fill_credit_cpl.py cost-per-lead.csv                                      # fills the scheduled copy and the preview

The cross-check compares cost per lead x approved credits with the headline dollar total. A gap above about 10% means the two use different definitions.

The data team must confirm: (a) average cost per lead by trade and by call type, and what it averages (charged leads in these accounts over the same window);
(b) that "accounts" per trade are the accounts behind that trade's credit requests, and that dividing by them is the right "per business" figure
(accounts that joined mid-window count in full, so the figure is an average in the window, not an annualised full-year account);
(c) that one approved credit request is one credited lead. The data file has no split of approved credits by trade AND call type, so per-trade dollars use the trade's single cost per lead.

## 3. Cap split and 108 per account (CAP_SPLIT_PENDING)

Held copy and the numbers behind it:
- 13,967 requests minus 3,337 "No credit, cap reached" = 10,630 reviewed. 1,570 / 10,630 = 14.77% (14.8%, about 1 in 7).
- Of the 12,397 not approved: 3,337 (26.9%) cap answers, 9,060 (73.1%) reviewed and not approved.
- 13,967 requests / 129 accounts = 108.27, about 108 per account in the window. The page frames it as observed, not proven, and says Google does not publish how its limit is set.

NOTE on the owner's angle "Google's cap blocks more credits than lead quality does": the numbers do NOT support it. Cap answers (3,337) are fewer than
requests reviewed and not approved (9,060). The held section says only what the data supports (about 1 in 4 requests never got a judgment on the lead).
It also leaves out "most businesses never file enough to reach the limit": the data has no information about other businesses.

The data team must confirm: (a) the 3,337 cap-reached requests are a separate group from the 1,570 approved (no request counted in both), with the same window;
(b) the 129 accounts are all the accounts with credit requests in the window (so 108 is requests per account in the window, partial-year accounts included);
(c) that no request is counted twice. If (a) fails, run `--drop` and remove the 14.8% angle.

## What blocks publishing, in summary

`scripts/scheduled_publish.py` HOLDS on `CREDIT_DOLLARS_PENDING`, `CREDIT_CPL_PENDING`, `CAP_SPLIT_PENDING`, `VIDEO_ID_PENDING` or an unfilled
`[CREDIT_DOLLARS...]`, `[CREDIT_CPL_...]` or `[CREDIT_PERBIZ_...]` token. Posts that link to the study (pay-per-lead Jan 7, credits guide Jan 25) are held while it is unpublished.
There is no automatic rate-first fallback. If the owner decides to publish without the dollar figures, the last rate-first version is in commit a2c7306.
