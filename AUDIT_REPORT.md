# Trust & Conversion Audit — Bohubrihi vs. Competitors

Date: 2026-07-04
Sites audited:
- **Bohubrihi** (ours): homepage + `/bundle/1` (15 Days Hair Care Challenge — our most-promoted product)
- **Moonskin** (competitor 1): `/products/serum-combo`
- **Naturals by Rakhi** (competitor 2, JS-rendered): homepage + `/products/complete-hair-therapy`

Legend: ✅ Have · 🟡 Partial · ❌ Missing

## Part 1 — Urgent bug fixed before this audit

Site logo (header, footer, favicon, admin panel) was pointing at the Supabase Storage URL that got
emptied during the R2 migration. Root cause: `logo_url` was the only image-type site setting read
raw via `get_setting()`/a route param, bypassing the `image_url()` Supabase→R2 rewrite every other
image field already goes through. Fixed by routing all 5 call sites through `image_url()` and
correcting the stored production DB value directly. Deployed same session (commit `696ce67`).

## Part 2 — Comparative scorecard

| # | Trust/Conversion Element | Bohubrihi | Moonskin | Naturals by Rakhi |
|---|---|---|---|---|
| 1 | Social proof near buy button (count/reviews/rating) | ❌ None on bundle page | 🟡 "113,883+" customers, no star rating | ✅ 4.9★ (12 reviews) + 253,412+ happy customers, 88% positive |
| 2 | Delivery fee transparency (in/out Dhaka + free threshold) | 🟡 Free-over-2500 stated; no explicit in/out-Dhaka fee split | ✅ Dhaka ৳80 / Outside ৳150, free over ৳2000 | 🟡 Free-delivery framing implied, no explicit fee table found pre-cart |
| 3 | Refund/return guarantee visibility | ❌ Not on product page (Returns page exists but unlinked from product) | ✅ Stated plainly in FAQ + "Easy Returns" badge | ✅ Return & Refund Policy linked in footer, mentioned in FAQ tab |
| 4 | Before/After section | ❌ None | ✅ Before/after images on product page | ✅ Before/after with "80% Hair Growth" callout |
| 5 | "Best for" / concern-matching | ❌ None | ✅ "All hair types" + 3 named concerns | 🟡 Implied by product copy, not a structured section |
| 6 | Ingredient transparency (hero + full list) | ❌ No ingredients shown on bundle page | ✅ 4 hero ingredients + full list modal + origin/shelf-life | ✅ Ingredients tab present |
| 7 | Usage instructions (steps/video) | ✅ Detailed 4-step routine (best of the three, but wall-of-text) | 🟡 3-step, 3 scenarios, no video | ✅ "How to Use" tab; separate video reviews section |
| 8 | Objection-handling FAQ on product page | 🟡 One inline Bangla warning, no structured FAQ | ✅ 4-question FAQ (efficacy, frequency, refund, fees) | ✅ FAQ tab (3 questions incl. re: repackaging trust concern) |
| 9 | Payment trust signals (COD badge, banner) | 🟡 COD mentioned in text only | 🟡 Payment banner shown, no explicit COD badge | ✅ COD badge + BSTI/ISO/GMP certification badges |
| 10 | Order tracking | ❌ None visible | ✅ Linked to RedX tracking | 🟡 Not surfaced on product page (may exist post-order) |
| 11 | Policy pages & footer completeness | 🟡 Shipping/Returns/FAQ present; About Us listed but no standalone Privacy/Terms page confirmed | ✅ Refund Policy, Terms, About, Contact all in footer | ✅ Full set: Terms, Privacy, Return & Refund, Customer Policies |
| 12 | Contact options (real page, phone/WhatsApp/Messenger) | 🟡 Messenger FAB exists site-wide, but "Contact Us" nav/footer links wrongly point to `/faq` (bug, fixed this session) | ✅ Contact Us page in footer | ✅ Phone hotline, WhatsApp number, 2 physical outlet addresses, email |
| 13 | Testimonials quality/quantity | ❌ Only 1 testimonial shown site-wide, no verified badge | 🟡 None found on the product page itself | ✅ 5+ named "Verified Buyer" testimonials + dedicated video reviews section |
| 14 | Page speed / mobile experience | 🟡 Not lab-tested this session; prior work already added lazy-loading, caching, and mobile-overflow fixes (see git log) — likely reasonable but unverified against competitors | Not measured | Not measured (JS-heavy SPA-style storefront; likely heavier initial load) |

**Headline takeaway:** Bohubrihi's single biggest gaps are (a) essentially zero social proof and zero
ingredient/before-after content on the product page that gets the most traffic, and (b) a completely
disconnected trust layer — refund policy, contact info, and reviews all exist somewhere on the site but
none of them are surfaced at the point of purchase. Both competitors put reviews, guarantees, and
ingredients directly next to the buy button; we currently put none of them there.

## Part 3 — Top 10 improvements, ranked by impact vs. effort

| Rank | Improvement | Trust Impact | Build Effort | Notes |
|---|---|---|---|---|
| 1 | Add a real review/testimonial system to product pages (count + stars near Add to Cart) | High | Medium | `Review` model already exists (used for `avg_rating` on `/product/<id>`) but bundles have no review capability, and testimonials aren't surfaced product-side at all |
| 2 | Add explicit delivery fee table (Dhaka vs. outside Dhaka) instead of just a free-delivery threshold | High | Low | Pure copy/template change in the announcement bar + product/bundle pages |
| 3 | Surface refund/return guarantee directly on product & bundle pages (not just a buried policy page) | High | Low | One sentence + link to `/returns`, same pattern Moonskin uses |
| 4 | Add ingredient list section to product/bundle pages | High | Medium | Needs a new DB field (or reuse `Ingredient` model relations) — schema-adjacent, flagged for a future session per your "no schema changes" constraint |
| 5 | Add Before/After section to bundle/product pages | High | Medium | Needs image upload UI for before/after in admin (like the existing standalone `BeforeAfter` model — could potentially attach to products) |
| 6 | Fix "Contact Us" link (nav + footer) pointing to `/faq` instead of a contact channel | Medium | Trivial | **Implemented this session** |
| 7 | Fix footer copyright year hardcoded to 2024 | Low | Trivial | **Implemented this session** |
| 8 | Shorten bundle card description on homepage (full Bangla usage instructions currently dumped in the card) | Medium | Trivial | **Implemented this session** |
| 9 | Add COD / payment trust badges near the buy button | Medium | Low | Visual/copy addition, no schema change |
| 10 | Add a structured objection-handling FAQ block to product/bundle pages (reuse existing `ProductFAQ` model, extend to bundles) | Medium | Medium | `ProductFAQ` already exists for products; bundles have no equivalent |

### Backlog (not implemented today — everything below rank 5, plus anything schema-touching)
- Ingredient list section (needs schema decision)
- Before/After on product/bundle pages (needs schema decision)
- COD/payment trust badges
- Bundle-level FAQ support
- "Best for" / concern-matching section on product & bundle pages
- Order tracking surfaced post-purchase (courier tracking link)
- Lab-test page speed (Lighthouse) against both competitors — not measured this session
- Confirm standalone Privacy Policy / Terms pages exist (only About/Shipping/Returns/FAQ confirmed in code)

## Quick wins implemented this session (Part 3 items a–c)
- (a) Footer copyright year — now computed dynamically instead of hardcoded `2024`
- (b) "Contact Us" links (nav + footer) — now point to the Messenger channel instead of `/faq`
- (c) Bundle card description on the homepage — truncated; full description remains on the bundle detail page

No checkout logic, payment flow, or database schema was touched this session.
