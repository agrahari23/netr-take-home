
import fs from "node:fs";
import path from "node:path";
import { LOCALITIES, KEYWORDS, CRAWL, PATHS } from "./config.js";
import { readJson } from "./util.js";
import { pagePath } from "./crawl.js";

const COLUMNS = ["locality", "keyword", "position", "product", "brand", "sponsored", "price",
                 "in_stock", "units_available", "store_id", "crawled_at"];
const cell = (v) => { const s = String(v ?? ""); return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };

export async function buildCsv(out = PATHS.csv) {
  fs.mkdirSync(path.dirname(out), { recursive: true });
  const stream = fs.createWriteStream(out, { encoding: "utf8" });
  const write = (line) => (stream.write(line + "\n") ? null : new Promise((r) => stream.once("drain", r)));
  const finished = new Promise((res, rej) => { stream.on("finish", res); stream.on("error", rej); });

  await write(COLUMNS.join(","));
  let rows = 0, dupes = 0;
  const missing = [];
  for (const loc of LOCALITIES) {
    for (const kw of KEYWORDS) {
      let position = 0;
      const seen = new Set(); // a product can show on two pages; keep its first (higher) slot
      for (let page = 0; page < CRAWL.maxPages; page++) {
        const saved = readJson(pagePath(loc.locality, kw, page));
        if (!saved) { if (page === 0) missing.push(`${loc.locality.split(",")[0]} | ${kw}`); break; }
        for (const p of saved.products) {
          const key = p.variant_id || p.product;
          if (seen.has(key)) { dupes++; continue; }
          seen.add(key);
          // position = on-screen slot across pages (1 = top), sponsored and organic together
          const row = { locality: loc.locality, keyword: kw, position: ++position, ...p,
                        store_id: p.store_id || saved.meta.store_id, crawled_at: saved.meta.crawled_at };
          await write(COLUMNS.map((c) => cell(row[c])).join(","));
          rows++;
        }
        if (saved.meta.has_reached_end || !saved.products.length) break;
      }
    }
  }
  stream.end();
  await finished;
  console.log(`wrote ${rows} rows to ${out}${dupes ? ` (${dupes} repeated cards across pages dropped)` : ""}`);
  if (missing.length) console.log(`  not crawled yet: ${missing.join("; ")}`);
  return { rows, missing };
}
