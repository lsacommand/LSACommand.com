# Booking campaign links

Use a campaign slug such as `google-lsa-walkthrough`.

- YouTube descriptions use `https://lsacommand.com/book/?utm_source=youtube&utm_medium=video&utm_campaign=<slug>`
- X posts use `https://lsacommand.com/book/?utm_source=x&utm_medium=social&utm_campaign=<slug>`

Use campaign labels only. Keep names, emails, phone numbers and other personal information out of tracking parameters. The five supported fields are `utm_source`, `utm_medium`, `utm_campaign`, `utm_content` and `utm_term`. An untagged visit can get a source of `youtube` or `x` from its referrer hostname.

The first and latest attributed touches are saved for 90 days, with session storage as a fallback. Untagged internal and direct navigation preserve both touches. The Cal.com iframe receives the latest touch as standard UTM parameters and both touches as prefixed metadata. GA4 receives the same campaign fields on `book_start`, `booking_complete` and `generate_lead`. The start event fires when the calendar loads. The tracking code uses campaign and CTA data only and never reads booking form fields or customer details from confirmation messages.
