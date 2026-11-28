Raw QuickShelf responses exactly as the crawler received them (from `raw_responses`), one per kind.
`body` is the server's JSON; the rest is what the crawler recorded about the attempt.

| File | What it shows |
|---|---|
| `ok__…_p1.json` | a normal page: 8 results, `total`, `has_next` |
| `ok_last_page__…_p3.json` | last page of a 20-result search: 4 rows, `has_next: false` |
| `empty_total0__…json` | a genuine empty result: `total: 0` is present. Stored as "no results" |
| `soft_empty__no_total_field.json` | the disguised failure: 200, `results: []`, **no `total`**. Retried. It is for matcha in Pune, which really is empty: compare with `empty_total0…`, the ONLY difference is the missing `total` |
| `http_502__…_p2.json` | the persistent 502 on pages 2-3 for some stores on one day. Gave up after 4 tries |
