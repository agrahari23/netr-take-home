# Netr take-home: Peakfuel shelf monitor

> Still to come: the main choices across the whole project, what was left out, the full scaling plan, and where I
> disagreed with the AI.

## What's here

| Folder | What it is |
|---|---|
| `zepto-crawler/` | **Part 1.** Zepto crawler (Node), its CSV, raw responses and write-up |
| `backend/` | **Part 2.** Mock platform, crawler, SQLite storage, data checks, API and ask-box (Python) |
| `frontend/` | **Part 2.** The morning dashboard, with the ask-box (React) |
| `ai-chat-logs/` | AI chat logs: Part 1 and Part 2, each as `.md` (easy to read) and `.jsonl` |

```
Part 1   zepto.com ──► zepto-crawler ──► output/zepto_search.csv

Part 2   quickshelf_mock.py ──► crawler ──► SQLite ──► checks ──► API ──► dashboard + ask-box
              :8765                    backend/data/                :8000        :5173
```

Part 2 doesn't use Part 1's data, so you can run either on its own.

**You need:** Node 20.19+ or 22.12+ (Part 1 alone works on any Node 20+), and Python 3.10+ (the mock needs it).
Commands are for macOS or Linux, and each step starts in the project's main folder. On Windows, use
`venv\Scripts\activate` instead of `source venv/bin/activate`, and `copy` instead of `cp`.

## Part 1: Zepto crawler

The results are already here, so you don't need to run anything to see them:

- `zepto-crawler/output/zepto_search.csv`: 2,388 rows, 3 addresses x 10 keywords
- `zepto-crawler/data/raw-samples/`: some of the raw responses
- `zepto-crawler/WRITEUP.md`: how I got the data, how I checked it, and what I couldn't get

To run it yourself (nothing to install):

**Step 1. Copy a browser session.** Zepto's bot check needs a real browser, so a person does this part. Open zepto.com,
then DevTools > Network. Search for something, right-click any `bff-gateway.zepto.com` request, and choose **Copy >
Copy as fetch (Node.js)**. Paste it into `zepto-crawler/session.txt`. It contains your login session: Git ignores the
file, and you shouldn't share it.

**Step 2. Check the addresses (optional).** Shows which Zepto stores serve each address. It uses the saved result if
there is one; add `--refresh` to look the addresses up again.

```bash
cd zepto-crawler
node src/cli.js locate
```

**Step 3. Crawl.** This also writes the CSV, **replacing the one in the repo**. To keep the original, copy it first.

```bash
cd zepto-crawler
node src/cli.js crawl
```

You can stop it with Ctrl+C and run the same command to continue. If the session expires, it pauses: paste a new one
into `session.txt` and it carries on. `node src/cli.js csv` rebuilds the CSV from pages already saved on your computer.
Don't run it in a fresh copy: the saved pages aren't in the repo, so there'd be nothing to build the CSV from.

More detail: `zepto-crawler/README.md`.

## Part 2: backend

**Step 1. Install.**

```bash
cd backend
python3 -m venv venv            # Python 3.10 or newer
source venv/bin/activate
pip install -r requirements.txt
```

**Step 2. Add an AI key (only for the ask-box).** Everything else works without one.

```bash
cd backend
cp .env.example .env            # skip if you already have a .env: this replaces it
```

Then set `LLM_API_KEY` in `backend/.env`. It's set up for Groq; for other options, see [Ask-box](#ask-box).

**Step 3. Start the mock platform.** Leave it running in its own terminal.

```bash
cd backend
source venv/bin/activate
python quickshelf_mock.py       # http://127.0.0.1:8765
```

**Step 4. Crawl,** in a second terminal. In my test, the full crawl took about 12 minutes
and the retry about 1 more.

```bash
cd backend
source venv/bin/activate
python -m app.crawl_service.crawler
python -m app.crawl_service.crawler --retry-failed
```

- **To test stopping and restarting:** stop the first command at any point (Ctrl+C, or `kill -9`), then run it again.
  It continues where it stopped, and no page is stored twice. Once it's finished, running it again fetches no search
  pages.
- **Why there's a second command:** the mock fails at random, so now and then a page fails all 4 tries. A normal
  restart doesn't retry those pages, but `--retry-failed` does. Nov 9 will still have 110 failed pages, because the mock
  always fails on pages 2 and 3 at 5 stores. The checks report that gap.

**Step 5. Run the checks.** Do this after every crawl: the dashboard uses the results. Keep the mock running, because
one check fetches 60 pages again and compares them.

```bash
cd backend
source venv/bin/activate
python -m app.checks_service.checks
```

The last line should be `verdict: TRUSTED_WITH_GAPS`. The main gap is Nov 9; the checks also list what the platform
doesn't provide, such as sales and ad spend. If the verdict is `UNTRUSTED`, the dashboard and ask-box hide their
numbers.

**Step 6. Start the API.** Leave it running. You can stop the mock now.

```bash
cd backend
source venv/bin/activate
uvicorn app.main:app --port 8000    # API docs: http://127.0.0.1:8000/docs
```

Restart the API after changing `.env`.

The data is in `backend/data/quickshelf.db` (created in step 4). To start again, stop the API and the crawler, then
delete `quickshelf.db` along with `quickshelf.db-wal` and `quickshelf.db-shm` if they're there.

## Part 2: frontend

**Step 7. Start the dashboard,** in a third terminal, with the API still running.

```bash
cd frontend
npm ci
npm run dev
```

Open **http://localhost:5173**. The ask-box is at the bottom of the page. Try "How did we do on protein bar this
week?", then tap one of the suggested questions. The data quality page is at `http://localhost:5173/#/quality`.

If the API is at a different address, start the dashboard with `VITE_API_URL=http://127.0.0.1:9000 npm run dev`. If the
dashboard isn't on port 5173, 5174 or 4173, add its address to `CORS_ORIGINS` in `backend/.env`.

**Step 8. Run the tests (optional).** They use their own temporary database, so your data isn't changed. They don't
need the mock or an AI key.

```bash
cd backend
source venv/bin/activate
python -m pytest tests -q
```

```bash
cd frontend
npm run lint
npm run build
```

To test the ask-box with a real AI model, see [How we know the answers are right](#how-we-know-the-answers-are-right).

### If something goes wrong

| Problem | What to do |
|---|---|
| `QuickShelf not reachable` | Start the mock (step 3). |
| The dashboard says "Can't load the data" | Start the API (step 6). If it says there's no data, run steps 4 and 5. |
| The ask-box says it isn't set up | Add the settings it names to `backend/.env`, then restart the API. |
| The ask-box is slow or over its limit | Your AI plan's limit was reached. Wait a minute, or see [Known limits](#known-limits). |
| The dashboard can't reach a running API | Check the API address and `CORS_ORIGINS` (step 7). |
| `address already in use` | Another program is using that port. Stop it, or use another: see step 7 for the API. For the mock, use `--port 9000` and set `QUICKSHELF_URL=http://127.0.0.1:9000` for steps 4 and 5. |

## The metric: first-screen share (top 8)

Every share number in the API and on the page is **first-screen share (top 8)**: the share of the
slots in positions 1-8 held by the brand, averaged across searches weighted by monthly search volume.
Positions 9+ are not counted. It is split into **organic + sponsored = total**, so owned and rented
visibility are never blended. The label and definition come from `/api/meta` (`metric_name`,
`metric_definition`) so the page can't drift from the backend.

A value is `null` with `state: "not_measured"` when nothing was measured, and `null` with
`state: "no_results"` when the platform genuinely returned 0 results. It is never shown as 0%.
A search where only page 1 was collected is `partial`, and that is fine for this metric: page 1 is
the whole first screen.

## Outage rule

A Peakfuel product is reported **out of stock at a store** when:

1. **Unit = one product at one store.** Stock is per dark store, so a one-store outage is real and
   actionable; there is no minimum number of stores. Multi-store outages are grouped in the summary.
2. **A day counts as "out" only if every sighting that day said out of stock.** A product is seen once
   per search it appears in; in this data two searches on the same day can disagree.
3. **A day with no sightings breaks the streak.** Not seen means not measured, not out of stock.
4. **Outage = ≥ 2 consecutive out days AND ≥ 4 out-of-stock sightings across them.**

Thresholds live in `backend/app/config/thresholds.py` (`OUTAGE_MIN_DAYS`, `OUTAGE_MIN_SIGHTINGS`) and
can be overridden per request: `/api/stock/outages?min_days=&min_sightings=`.

### Why these thresholds

Any product shows out of stock on ~8% of sightings at random. A rule that only counts days
raises many false alarms: Peakfuel has 484 product-store pairs, so three random out days in a row
happen somewhere in most crawls (that's how P062 at S05 looked like an outage). Requiring 4 out
sightings means the chance from noise is about 0.08⁴ ≈ 4 in 100,000 per window.

Between "≥ 3 days & ≥ 4 sightings" and "≥ 2 days & ≥ 4 sightings" we chose the faster one: missing a
real outage for a day costs more than one extra false alarm, so flagging P001 on Nov 12 instead of
Nov 13 is worth going from ~0.12 to ~0.16 false outages per 14-day crawl.

Regenerate this with `cd backend && python scripts/outage_sim.py` (seeded, about 8 s):

- out-of-stock rate per sighting, outside detected outages: **0.0799** (2885 of 36092 sightings, 6 brands)
- independence check, 6859 product-store-days seen twice:
  observed 0 / 1 / 2 out = 5785 / 1027 / 47; expected if independent = 5806 / 1009 / 44
- Peakfuel exposure: 484 product-store pairs over 14 days; seen 1x on 4550 days, 2x on 1724 days

| Rule (2000 simulated noise-only crawls, seed 1) | False outages per crawl | Ongoing outages on Nov 14, first flagged |
|---|---|---|
| ≥ 2 days | 22.65 | P001@S04 Nov 12, P001@S05 Nov 12, P021@S11 Nov 14, P103@S04 Nov 14 |
| **≥ 2 days & ≥ 4 sightings (production)** | **0.16** | P001@S04 Nov 12, P001@S05 Nov 12 |
| ≥ 3 days | 1.61 | P001@S04 Nov 13, P001@S05 Nov 13 |
| ≥ 3 days & ≥ 4 sightings | 0.12 | P001@S04 Nov 13, P001@S05 Nov 13 |
| ≥ 4 days | 0.11 | P001@S04 Nov 14, P001@S05 Nov 14 |

### The assumption behind it, and when it breaks

The simulation treats every sighting as independent noise. **That holds in this mock:**
`quickshelf_mock.py` seeds a separate RNG per (store, keyword, day) and draws stock once per row, so
the same product in two searches on the same day gets two independent draws (re-fetching the *same*
search returns the same draw). The data agrees: the observed 0/1/2-out split above matches the
independent expectation (χ² ≈ 0.6).

**On a real platform it would not hold.** Stock belongs to the product at the store, so two searches
on the same day would almost always agree, and "4 sightings" would overstate the evidence (two
same-day sightings are close to one observation). Real noise also looks different: mostly short real
outages, not coin flips. On real data I'd count distinct out days rather than sightings, and re-fit the
threshold on labelled history (for example, outages confirmed by the brand's own inventory feed).

## Ask-box

Fixed to the bottom of every page. Type a question in plain English; "Data used" under each answer opens the exact
rows (and any SQL) behind it.

**Run it:** copy `backend/.env.example` to `backend/.env`, fill in these settings, and restart the API.

| Variable | What it is |
|---|---|
| `LLM_PROVIDER` | `groq`, or `openai` (OpenAI or any OpenAI-compatible server; first run `pip install "langchain-openai<1"`) |
| `LLM_MODEL` | the provider's model id; it must support tool calling (example: `openai/gpt-oss-120b` on Groq) |
| `LLM_API_KEY` | the provider's key |
| `LLM_API_KEY2` | optional backup key (same provider and model), used only when the first reaches its usage limit |
| `LLM_BASE_URL` | optional: a different server address. The keys are sent there |

If a required setting is missing, the dashboard still works and the ask-box says which one. Questions, recent chat
and the looked-up rows are sent to the provider. Only `services/llm/providers.py` names a vendor; to add one, write
a function there and add it to `PROVIDERS`.

### How it works

`backend/app/ask_service/` (controllers -> services -> repos). Limits are in `backend/app/config/ask.py`.

1. **Look up.** The first model step must call a tool; it can't answer from memory. Shares, changes, drops and
   outages come from the same `metrics_service` functions as the page. If the data can't answer (units left, sales,
   ad spend, forecasts, other dates), the model calls `cannot_answer`, and the reply is our fixed wording.
2. **SQL, for the rest.** For counts, prices and listings, the model writes a SELECT. It runs on an in-memory copy of
   the trusted rows only: no duplicate stores, rejected responses or raw tables. SQLite itself blocks writes, other
   files and functions not on the allow-list, and there are limits of 2 seconds and 50 rows. It isn't used for shares,
   because those need weighting by search volume.
3. **Check.** Every number, date and product/store id in the draft must be in the data looked up for *this* question,
   with the right unit (26% is not 26 pts). It also compares the direction of point changes and rejects common
   phrasings that claim spending. SQL text and column names don't count as data, because the model wrote them. A
   failed draft gets one correction; if that fails too, it's withheld and only the data is shown.

**Other guardrails:** no numbers if the data checks failed (same as the page); 500-character questions; 10 questions a
minute per client; time and step limits; a filter for obvious prompt injection. That filter is easy to rephrase
around, so safety relies on the limits above. Answers are shown as Markdown
(`react-markdown`), including tables. HTML never runs, and links and images are turned off. The check reads the text
as it will be displayed, so formatting can't hide a wrong number.

**Next questions:** each reply suggests up to 3, based on what was looked up (its keyword, city or store, the biggest
drop, or the rival that gained). They're built in code (`services/followups.py`), so they use no model tokens. Each is
tied to a lookup and is only suggested if this data has results for it. Questions still remembered from this chat
aren't repeated. None are suggested when a question is blocked or the data failed its checks.

**Memory:** the last 6 exchanges of the current chat, kept in the API process and never saved. It's cleared by "New
chat", 30 idle minutes or an API restart; refreshing the page starts a new chat. It only helps with follow-ups
("and in Pune?"): numbers are always looked up again.

### How we know the answers are right

`backend/tests/ask/eval_cases.py` has 20 questions with hand-worked answers (arithmetic in the comments), on fixture
data loaded through the real crawler and checks. They're used in two ways:

```
cd backend
python -m pytest tests -q                                                # no key needed
RUN_LIVE_EVALS=1 python -m pytest tests/ask/test_evals_live.py -v --tb=short   # real model: needs a key, uses quota
```

- **Offline:** the right lookup returns the hand-worked numbers, and the check accepts the right answer. This tests
  the tools and the check, **not** whether the model picks the right tool.
- **Live:** the real model must pick a suitable tool, give the right answer and avoid specific mistakes.

### Known limits

- **Right number, wrong owner.** The check proves a number was looked up, not whose it is. "We're up 25 pts", when
  that's Brawn's figure, passes. Two of the 20 wrong-answer examples do this; an offline test records them as known
  misses, and the live evals look for them. Wording without figures isn't checked either.
- **Generated SQL can be valid but wrong,** such as a missing filter, so the query is always shown. A query could
  also return a typed-in value; we require it to read a table and tell the model not to, but can't rule it out.
- **Usage limits.** Each model call starts at about 2,400 tokens, and a question takes at least two calls. A limit of
  8,000 tokens a minute allows about one question a minute. The ask-box waits for the limit to reset when that fits
  its 75-second limit; if not, it says when to try again. With `LLM_API_KEY2` set, it switches to that key first and
  waits only if both are limited. Groq's limits are per organization, so a second key from the same one adds
  nothing. Regular use needs a higher limit.
- **One API process, no login.** Memory and rate limits are per process; with several, move both to Redis. Behind a
  proxy, pass the real client address, or everyone shares one limit. Add login before putting it online.
- **The SQL copy is rebuilt for each query** (about 0.12 s for 36,000 rows). At 40 stores x 150 keywords x 4 crawls a
  day, use a read-only database role limited to equivalent views instead.
