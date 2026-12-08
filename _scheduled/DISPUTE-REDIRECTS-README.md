# Dispute page redirects (Dec 3, 2026)

Ryan, Dec 3, 2026, 5:44 PM: "I trust you to do what needs to be done there". Instead of rewriting the dispute posts' CTAs, the dispute-focused pages are permanently redirected (vercel.json, "permanent": true, which Vercel serves as 308) to live pages that do not imply LSA Command does dispute work. The page files stay in the repo, but visitors never see them. They are removed from sitemap.xml.

| Old path | Redirects to (now) |
| --- | --- |
| /blog/how-to-dispute-google-lsa-leads/ (and index.html) | /local-service-ads/ (hub, "Lead quality, feedback, and credits" section) |
| /blog/lsa-lead-disputes-agencies/ (and index.html) | /blog/bad-google-lsa-leads/ |
| /tools/lsa-lead-dispute-helper/ (and index.html) | /blog/bad-google-lsa-leads/ |
| /lsa-lead-disputes/ and /lsa-lead-disputes/:path* (older rule) | /lsa-notes-and-notifications/ |

No other live, scheduled or /p/ page links to these three pages (checked with rg; scripts/check_seo.py also fails on any new link to them).

## When the credit study publishes

Automated since Dec 8, 2026. The study's entry in `_scheduled/schedule.json` (publish_at 2026-12-14T11:30:00-05:00) carries a `redirects` list. In the same run that publishes the study, `scripts/scheduled_publish.py` repoints the six dispute rules above to `/blog/google-local-services-ads-credit-approval-rate/`. The older /lsa-lead-disputes/ rules are left as they are.

The study is held while its HTML contains `CREDIT_DOLLARS_PENDING` (the dollars-credited figure from the data team). Nothing is repointed until it actually publishes. After it goes live, check that each old URL returns 308 to the study and update the table above.
