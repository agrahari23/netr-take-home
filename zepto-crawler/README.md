# Zepto search crawler (Part 1)

Collects Zepto search results for 3 Bengaluru addresses × 10 keywords by calling the same
endpoints zepto.com calls. Node 20+, no dependencies.

## Run

```bash
# 1. session: on zepto.com, DevTools > Network > any bff-gateway.zepto.com request >
#    Copy > "Copy as fetch (Node.js)" and paste it into session.txt
# 2. crawl (resumable; re-run any time, finished pages are skipped)
node src/cli.js crawl          # -> output/zepto_search.csv
# other commands
node src/cli.js locate         # just resolve the 3 addresses to stores
node src/cli.js csv            # rebuild the CSV from data/pages/
```

If the session expires mid-crawl, the crawler pauses and prints instructions; paste a fresh
"Copy as fetch" into `session.txt` and it continues by itself.

## How it works

```
session.txt ──► ZeptoClient ──► resolve address ──► store context ──► search ──► page checks ──► data/pages/*.json ──► CSV
                    │            autocomplete         get_page          search      store match      (checkpoint)        (streamed)
                    │            place details        storeServiceable  + store     page-0 empty
                    │                                 Response          headers     dedupe
                    └── response handling: 200 ok │ 202 WAF / 401 → wait for fresh session │ 403 → save + stop
                                               429 / 5xx / timeout → backoff + jitter, then 60s crawl-wide cooldown
```

| File | Role |
|---|---|
| `src/config.js` | addresses, keywords, pacing, retry limits, paths |
| `src/session.js` | reads `session.txt`; waits for a fresh paste when the session expires |
| `src/client.js` | every HTTP call; status handling; per-request log in `data/run-log.jsonl` |
| `src/locations.js` | address → lat/lng → store ids (cached in `data/locations.json`) |
| `src/crawl.js` | locality × keyword × page loop, checks, checkpoints |
| `src/parse.js` | search response → the fields we keep |
| `src/csv.js` | page files → `output/zepto_search.csv` (streamed) |

## Outputs

- `output/zepto_search.csv`: `locality, keyword, position, product, brand, sponsored, price, in_stock, units_available, store_id, crawled_at`
- `data/raw-samples/`: full raw search responses (page 0 of *protein bar* and *peanut butter* per address) and the `get_page` responses used to pick each store
- `data/pages/`: compact per-page records (the checkpoint the CSV is built from)
- `data/locations.json`: how each address was resolved
- `data/run-log.jsonl`: one line per HTTP call (status, outcome, latency)

See `WRITEUP.md` for how the data was obtained and checked.
