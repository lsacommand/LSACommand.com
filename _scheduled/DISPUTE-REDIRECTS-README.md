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

The credit approval rate study (preview: /p/c6fpBxUtVthioHXUVhfejLDz/google-local-services-ads-credit-approval-rate/, proposed live URL /blog/google-local-services-ads-credit-approval-rate/) is not published yet. When it goes live, repoint these redirects to it:

1. In vercel.json, change the destination of the six dispute rules above (and consider the older /lsa-lead-disputes/ rules) to `/blog/google-local-services-ads-credit-approval-rate/`.
2. Do this in the same commit that publishes the study, so the redirects never point at a URL that does not exist yet.
3. Run `python3 scripts/check_seo.py` and confirm 0 problems, then check each old URL returns 308 to the study.
4. Update this table.
