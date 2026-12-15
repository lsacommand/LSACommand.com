# LSA Command updates (newsletter) home on lsacommand.com: plan

Status (Dec 9, 2026): preview only, nothing live, not in the sitemap. First edition draft due Fri Dec 11, 2 PM ET.
Preview: /p/TYrget09wRpWvB0SM22ebDR4/updates/ (index) and /p/TYrget09wRpWvB0SM22ebDR4/updates/2026-12-edition-template/ (edition template).

## URL structure
- No changelog or updates path existed in the repo (checked Dec 9, 2026; no /updates, /changelog or /whats-new pages or redirects).
- Index: /updates/  ("What's new in LSA Command").
- Each edition: /updates/<yyyy-mm>-<slug>/  for example /updates/2026-12-lead-ratings/. Slug = 2 to 4 words from the edition's main update.
- Kept separate from the blog's "LSA updates" filter, which covers Google's own LSA changes. /updates/ is LSA Command product news.

## Placement
- Footer, Product column: "What's new" link to /updates/ (added on the preview footer only).
- Not in the main nav (it is already full). Optional later: a "What's new" link in the blog index hero.

## Schema
- Index: CollectionPage + Blog (blogPost list of editions) + BreadcrumbList (Home > What's new).
- Edition: BlogPosting (author Organization "The LSA Command Team", isPartOf the /updates/ Blog, articleSection "What's new") + BreadcrumbList (Home > What's new > edition).

## Indexing
- Index: indexed and added to sitemap.xml once the first edition is live.
- Editions: indexed when they have at least about 300 words of original copy with at least one guide link; a short edition gets noindex,follow so it does not count as thin content. Each indexed edition goes into sitemap.xml on publish.

## Linking
- Each update item ends with "Read more" to the blog guide or feature page on that topic, anchored with that page's keyword (title or H1), never the brand name.
- A Related guides list near the end, plus "All LSA Command updates" and previous edition links.
- When an edition covers a topic with a blog post, add a link back from that post to the edition only if Ryan wants it (optional).

## Email signup
- The site has no newsletter signup form or backend (only the audit form at /api/audit-request and the calculator forms). We do not invent one.
- Until a form is approved and connected (for example a GoHighLevel form), the email slot stays empty and the CTA is the existing /book/ walkthrough.

## Privacy scrub (every edition, before it goes on the site)
- Remove every client name, client business name, client phone number, live phone number, address and screenshot with real data.
- Only public contacts: 989-712-4370 and lsacommand.com. Screenshots use example data only.

## Publish steps for each edition (from the approved email draft)
1. Get Ryan's approval of the email draft in his own words (direct or relayed verbatim by Grok Bot).
2. Copy the approved email into the edition template; set slug /updates/<yyyy-mm>-<slug>/, title, meta, H1, date, byline "By the LSA Command Team".
3. Scrub client names and numbers (above). Apply content rules: Google LSA only, notes and notifications (never alerts), no dashes, no bot wording, no Accelerate or Convertly, $175 per month per location with voice AI included.
4. Add a Read more guide link per item, the header image, schema, and the new card on the /updates/ index.
5. Run scripts/ocr_images.py and scripts/check_seo.py (0 problems); get 10/10 from the reviewer on the fixed rubric.
6. Push a noindex /p/<token>/ preview, send Ryan a screenshot and link, and publish only after his approval, on a Monday or Thursday slot at 11:30 AM ET (counts toward the 2 posts per week limit unless Ryan says otherwise).
7. On publish: add the URL to sitemap.xml, add the footer link site-wide (first edition only), request indexing in Search Console.
