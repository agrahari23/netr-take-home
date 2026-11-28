# TODO

Status as of 2026-11-28. Run: `cd backend && uvicorn app.main:app --reload --port 8000` and `cd frontend && npm run dev`.
Tests: `cd backend && python -m pytest tests -q` (75 passing).

## Done

**Pipeline (Part 2)**
- Crawler: resumable + idempotent (SQLite job queue, one transaction per page), handles 429 / 5xx / soft-empty / timeouts / store mismatch.
- Checks: coverage, page consistency, response identity, duplicate stores, re-fetch sample, not-measured; verdict per run.
- Metrics API: first-screen share (top 8), organic/sponsored split, losses by keyword x city (change-point "since", gainer, stock, per-store), outages, competitors, summary, SERP drill-down, data quality.
- Outage rule agreed (>= 2 days and >= 4 sightings), evidence in `backend/scripts/outage_sim.py` and the README.
- CORS for Vite dev (5173/5174) and preview (4173); extra origins via `CORS_ORIGINS`.

**Dashboard**
- One page: trust strip, problem-first headline (with "All stable" / "Watch" / "Untrusted" fallbacks), 3 tiles, where we lost ground, evidence chart, out of stock, who holds the shelf, data notes. Separate data quality page at `#/quality`.
- Black & white; colour only for status, always with an icon/word. Light theme only. Works at phone width.
- Frontend structure: `api/` -> `hooks/` -> `contexts/` -> `features/` -> `pages/`; lint clean.

**Review fixes (all done and checked on the running app)**
- [x] Organic + sponsored add up to the total shown (largest-remainder rounding, backend and frontend).
- [x] One comparison everywhere: tiles and "who holds the shelf" both compare the latest day vs the 7 days before the drop; every number has its window beside it.
- [x] Tile baseline excludes post-drop days ("vs Nov 4-10, before the Nov 11 drop"), not the contaminated prior 7 days.
- [x] Data notes in plain words ("Nov 9: at 5 of 11 stores only the top 8 were collected..."); raw check output moved to the data quality page.
- [x] Trust strip says "5 of 11 stores", not "some stores".
- [x] "▼ 3 pts" (no double negative); "1 pt" vs "pts".
- [x] "21 stable + 1 with no results (matcha powder in Pune)", not "22 stable".
- [x] "Held"/"share rose", never "bought": claims stay within what the data shows.
- [x] Tooltip explaining first-screen share (tap on phone, hover on desktop).
- [x] Bigger base font, wider container, more padding.

## Left

**Ask-box (Part 5): the sidebar**
- [ ] Sidebar UI: docked right on desktop, bottom sheet on phone; question box, answers, "data used" under each answer.
- [ ] Backend `POST /api/ask`: LLM with tool calls onto the SAME services the page uses (summary, losses, trend, competitors, outages, serp, quality), so answers match the page.
- [ ] Model + key from env (`LLM_PROVIDER`, `LLM_MODEL`, `*_API_KEY`) so reviewers can run it with their own key.
- [ ] Anchor relative dates to the data ("yesterday" = latest day in data, not today).
- [ ] Refuse to guess: unmeasured -> say so; questions outside the data -> say what isn't available.
- [ ] Eval set: ~20 questions with hand-checked answers (incl. traps: "how many units in stock?", "what did Brawn spend?", matcha in Pune, a duplicate store), run as a test.

**Deliverables**
- [ ] README: how to run, main choices and why, what was left out, scaling to 40 stores x 150 keywords x 4/day, where I disagreed with the AI.
- [ ] Export the Part 2 AI chat logs into `ai-chat-logs/`.
- [ ] Frontend tests (start with `lib/format.js` `apportion()`, which must match the backend rule).

**Nice to have**
- [ ] Crawler: stop retrying a store/day once page 2 has 502'd 4 times (saves ~440 requests per full crawl here).
- [ ] Code-split recharts (bundle is ~650 kB).
