# Credit approval study: filling the dollars-credited headline

Post: `_scheduled/google-local-services-ads-credit-approval-rate/` (publishes 2026-12-14 11:30 AM ET once filled).
Preview: `/p/c6fpBxUtVthioHXUVhfejLDz/google-local-services-ads-credit-approval-rate/`.

The dollar amount credited back is the priority headline (Ryan, Dec 8, 2026). The page is already built dollar-first.
Tokens sit in every slot that leads with it:

| Slot | Copy once filled (example $184,320) |
|---|---|
| `<title>`, og:title, twitter:title, schema headline, breadcrumb, blog card title | Google Local Services Ads Credit Approval Rate: $184K Credited Back |
| H1 | Google Local Services Ads Credit Approval Rate: $184,320 Credited Back, 11.2% of Requests Approved |
| Meta, og and twitter description | Google credited back $184,320 across 129 LSA accounts in 365 days. The Google Local Services Ads credit approval rate was 11.2%: 1,570 of 13,967 requests. |
| First paragraph (lede) | Google credited back $184,320 to the 129 accounts LSA Command monitors over the 365 days ending December 8, 2026. The Google Local Services Ads credit approval rate was 11.2%: ... |
| Key figures headline and first item | $184,320 credited back by Google / $184,320 credited back by Google to the 129 accounts in the sample over the 365 days ending December 8, 2026. |
| OG image (`...-og.svg`, `#og-dollars`) | $184,320 / credited back by Google / 11.2% of credit requests approved |
| OG image alt, first FAQ, Sources, Dataset schema (USD PropertyValue) | filled the same way |
| Methodology "Dollars credited back:" | the `--definition` text |

Tokens: `[CREDIT_DOLLARS]` (full), `[CREDIT_DOLLARS_SHORT]` (title and card), `[CREDIT_DOLLARS_NUM]` (schema number), `[CREDIT_DOLLARS_DEF]` (methodology definition).
The preview shows `$[amount pending]` and `$[pending]` in the same places.

## Quick swap (when the data team sends the figure)

1. Confirm what the figure covers: approved credit requests only, or automatic credits too, and the same 365-day window.
2. From the repo root:
   `python3 scripts/fill_credit_dollars.py 184320 --definition "the total Google credited back to these accounts over the same 365 days, as recorded in LSA Command."`
   The script fills both copies, the OG images and the schedule.json card. It deletes the `CREDIT_DOLLARS_PENDING` markers, checks the JSON-LD parses, and prints the title and meta lengths. It fails if any token is left.
3. If the figure's definition changes the meaning (for example, it includes automatic credits), adjust the lede and key-figure sentence by hand.
4. Score the changed sections 10/10 on the fixed rubric. Then run `python3 scripts/check_seo.py` and push (one deploy).

## What blocks it until then

- `scripts/scheduled_publish.py` HOLDS the post, and every live-page patch tied to it, while `CREDIT_DOLLARS_PENDING` or any `[CREDIT_DOLLARS` token is in the HTML.
- `scripts/check_slot_live.py` reports it as HELD after 11:30 AM ET Dec 14.
- `scripts/check_overdue_scheduled.py` treats it as a deliberate hold.
- `scripts/check_seo.py` fails if a marker or token reaches any served page.
- Posts that link to the study (pay-per-lead Jan 7, credits guide Jan 25) are held while the study is unpublished.

There is no automatic rate-first fallback. If Ryan decides to publish without the figure, the last rate-first version is in commit a2c7306.
