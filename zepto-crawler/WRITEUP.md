# Part 1: Zepto search crawl

**Brand tracked: Yoga Bar.** **Output:** `output/zepto_search.csv` (2,388 rows: 3 addresses × 10 keywords × up to 3 result pages, positions 1–~90).

## How I got the data
I watched zepto.com's network traffic and call the same endpoints directly from Node, with no browser automation:
1. **Address → store.** These are the calls the site makes when you change address: `maps/place/autocomplete` (text → place_id), then `maps/place/details` (→ lat/lng), then `lms/api/v2/get_page`. The last one returns `storeServiceableResponse.storeId` + `secondaryStoreIds`. `user/customer/address/location` is also called by the site but carries no store data, so I skip it.
2. **Search.** `search-federator-service/api/v1/search?query=…&pageNumber=N`, with the store IDs sent in the `store_id`/`store_ids` headers. Those headers alone set the location: the same session returns Koramangala's products with Koramangala's stores and Whitefield's with Whitefield's.
3. **Parsing.** Results are the `PRODUCT_GRID` widgets, in display order. The "currently unavailable" list (`OOS_SEARCH_WIDGET`) is kept as `in_stock=no` at its on-screen place. "Similar products" widgets are dropped. Prices are converted from paise. `units_available` is Zepto's `availableQuantity`.

## How I checked it
- **Right location.** Every product's own `storeId` must be one of the stores resolved for that address, or the page isn't saved. All 2,388 rows passed. Each address got a different store pair, and 604 of the 673 products seen at all three addresses have different stock levels.
- **Complete.** No empty fields. All 125 out-of-stock rows have 0 units, and no in-stock row does. An empty page 0 is treated as a failure, not "no results".
- **Repeatable.** Compared with an independent crawl ~70 minutes earlier, top-10 order was identical for 27 of 30 address × keyword pairs.
- **Raw evidence.** Full responses are in `data/raw-samples/`, and every HTTP call is logged in `data/run-log.jsonl`.

## What I ran into
- **Bot check and sessions.** The API sits behind AWS WAF. An expired token returns **`202` + `x-amzn-waf-action: challenge` with an empty body**, not a 401. The token comes from a JavaScript challenge in a real browser. Headless Chrome solved it but was still blocked (`429`), and I chose not to disguise the client. So a person pastes one browser request ("Copy as fetch") into `session.txt`. On expiry the crawler pauses, waits for a new paste, and resumes. A session lasted 16+ minutes (~140 calls). `request-signature` changes per request in the browser, but one copied value was accepted for every call.
- **Rate limits.** Requests about 1 second apart drew sustained `429`s. Now: 2–3.5 seconds between calls, exponential backoff with jitter, then a 60-second crawl-wide cooldown. This run had 41 `429`s, all recovered.
- **Resumable.** One checkpoint file per address × keyword × page, written atomically. A restart skips finished pages. The CSV is rebuilt (streamed) from those files.

## What I couldn't get
- **Sponsored.** No response contains an ad marker: no sponsor/ad/campaign fields, and the `ads_*` fields are always 0. Every row says `sponsored=no`, which means *not detectable from the web API*, not *confirmed organic*. The ad-related fields are kept per row for re-checking.
- **True per-store ranking.** In 6 of 10 keywords the top 8 are identical at all three addresses; only stock differs. Ranking looks city-level.
- **An unattended daily run.** That needs the session step automated, which means beating the bot check. I'd solve it with the platform or a person in the loop, not by bypassing the check.

**Yoga Bar in brief:** #4 on *protein bar* everywhere (4 of the top 8 slots), #6–7 on *muesli*, about #65 on *peanut butter*, and nothing out of stock.
