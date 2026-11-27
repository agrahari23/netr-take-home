
export const LOCALITIES = [
  // `query` is what we type into Zepto's own address search (autocomplete); the first match is used.
  { locality: "Koramangala 5th Block, 560095", query: "Koramangala 5th Block, Bengaluru 560095" },
  { locality: "Whitefield (ITPL Main Road), 560066", query: "ITPL Main Road, Whitefield, Bengaluru 560066" },
  { locality: "Yelahanka New Town, 560064", query: "Yelahanka New Town, Bengaluru 560064" },
];

export const KEYWORDS = [
  "protein bar", "peanut butter", "greek yogurt", "cold coffee", "energy drink",
  "dark chocolate", "muesli", "ice cream", "chips", "paneer",
];

export const CRAWL = {
  maxPages: 3,                 // Zepto pages are 30-slot windows; 3 pages ~ first 90 slots
  delayMs: [2000, 3500],       // gap between requests; ~1s gaps triggered sustained 429s
  timeoutMs: 15000,
  maxAttempts: 5,              // per request: 1 try + 4 retries with exponential backoff + jitter
  backoffBaseMs: 1000,
  backoffCapMs: 10000,
  cooldownMs: 60000,           // whole-crawl pause when 429s outlast the per-request backoff
  maxCooldowns: 5,
  maxSessionRefreshes: 6,      // per run
  sampleKeywords: ["protein bar", "peanut butter"], // keep full raw responses for page 0 of these
};

export const SESSION = {
  file: "session.txt",         // DevTools "Copy as fetch (Node.js)" paste (gitignored)
  waitMinutes: 20,             // how long to wait for a fresh paste when the session expires
};

export const PATHS = {
  data: "data",
  locations: "data/locations.json",    // resolved address -> store context (cache)
  pages: "data/pages",                 // one compact JSON per locality x keyword x page (checkpoint)
  rawSamples: "data/raw-samples",
  csv: "output/zepto_search.csv",
  runLog: "data/run-log.jsonl",        // one line per HTTP call: time, endpoint, status, outcome
};
