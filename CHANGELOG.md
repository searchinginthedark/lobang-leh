## v2026.12.26

- feat: limit sign-up calls, take only real push services

## v2026.12.25.3

- fix: nothing behind the zoomed card or the filter sheet can be reached

## v2026.12.25.2

- fix: a search for "free food" lists free deals first

## v2026.12.25

- fix: errors stay on screen, and six more bad-condition bugs

## v2026.12.06

- perf: paved service worker, no more blank screen on a weak signal

## v2026.12.05

- perf: cold launch paints the cached deals first

## v2026.12.04

- fix: a quick double tap no longer zooms the page

## v2026.11.06

- security: stop anonymous GET /api/digest spending shared Redis on every call

## v2026.11.03.5

- sources: 10 Google News queries down to 5, so a Google outage alone no longer trips the 75% health floor

## v2026.11.03.4

- collect: retry transient fetch errors; serialise Google News with a breaker

## v2026.11.03.3

- iOS look: Filter opens a bottom sheet (grabber, two heights, drag to resize or close); Done closes the filters in both looks

## v2026.11.03.2

- iOS look motion: cards zoom to full screen (swipe down to close), sliding tab lens, collapsing title, scroll-in cards, symbol bounces, loading shimmer

## v2026.11.03

- iOS look (after the App Store Today tab) is the new default; the half-circle button switches back to the Sticker look

## v2026.10.22

- ci: drop the last GHA backup cron from collect.yml

## v2026.10.21.5

- Digest status names why the store failed, without echoing config

## v2026.10.21.4

- Morning digest: one push a day with the top 3 new deals

## v2026.10.21.3

- Easy to claim means a real walk-in discount; report a wrong card

## v2026.10.21.2

- Drop haze mask handouts; read a Telegram post's leading event date

## v2026.10.21

- Flag undated promos nobody has posted about for 5+ days
- ci: cut GHA backup crons to one daily safety net

## v2026.10.18.2

- Free tag from the headline only, not an excerpt's side perk

## v2026.10.18

- Full post text, what-it-takes ranking, and search by meaning

## v2026.10.17

- Add feature map + coverage test for headless verification
- Add ruff config enforcing encoding= on every open() (PLW1514)

## v2026.10.16

- fix: new-since survives a quick reopen; veto travel fairs
- feat: new-since bubble shows which deals are new; retire dbs_dining

## v2026.10.13

- feat: Sticker Scrapbook restyle with Juicy accents
- docs: restyle plan (Sticker Scrapbook base + Juicy accents)
- feat: area/MRT place line on cards, area filter, no-pill restyle
- fix: zero-yield sources (stale Eatbook feed, wrong CNA section, noisy gnews)
- fix: numbered best-of guides are not deals (user ruling)
- fix: live-audit misfires (crime, corporate, trade wraps, KL mall, Telegram ads)
- fix: strong deal signals decide from the headline; excerpts only tag
- fix: counted closures, business sales and layoffs are not deals
- fix: re-check stores today's classification on kept members
- fix: promo words count from the headline; foreign-topic and travel drops
- feat: local open counter and per-view day counts
- feat: fold search and chips behind a Filter button
- fix: veto supermarket household sales from the food feed
- feat: fresh-first Hot, score decays 8/day since last coverage
- feat: birthday perks with deterministic claim windows
- style: Plus Jakarta Sans type system
- feat: guided tour, adapted from news-radar
- style: label card type with a coloured pill; openings blue, not green
- feat: strict F&B filter, compact cards, paged lists
- chore: gitignore the local memory layer
- feat: scraper sources (Miss Lobang, DBS dining, HungryGoWhere)
- ci: checkout and setup-python to v7
- feat: LobangLeh v1 - SG F&B deals and openings radar
