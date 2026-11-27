
import path from "node:path";
import { LOCALITIES, KEYWORDS, CRAWL, PATHS } from "./config.js";
import { RateLimited } from "./client.js";
import { resolveLocation } from "./locations.js";
import { findProductCards, extractProduct } from "./parse.js";
import { readJson, writeJsonAtomic, sleep, between, slug } from "./util.js";

export const pagePath = (locality, kw, page) =>
  path.join(PATHS.pages, slug(locality.split(",")[0]), `${slug(kw)}__p${page}.json`);

export async function crawl(client) {
  const stats = { fetched: 0, skipped: 0, failed: [] };
  let cooldowns = 0;
  const total = LOCALITIES.length * KEYWORDS.length;
  let n = 0;

  for (const loc of LOCALITIES) {
    const where = loc.locality.split(",")[0];
    let resolved;
    while (!resolved) {
      try {
        resolved = await resolveLocation(client, loc);
      } catch (e) {
        if (e instanceof RateLimited && cooldowns < CRAWL.maxCooldowns) {
          cooldowns++;
          console.warn(`  rate limited — whole crawl cooling down ${CRAWL.cooldownMs / 1000}s (${cooldowns}/${CRAWL.maxCooldowns})`);
          await sleep(CRAWL.cooldownMs);
          continue;
        }
        console.error(`! ${where}: could not resolve location (${e.message}) — stopping; run again later`);
        stats.failed.push(`${where} | location`);
        return stats; // a rate-limited/blocked lookup means the next one would fail too
      }
    }
    const ctx = resolved.storeContext;
    const allowed = new Set(ctx.storeIds);
    console.log(`\n== ${where} -> stores ${ctx.storeIds.map((s) => s.slice(0, 8)).join(" + ")} (${resolved.matched_address})`);

    for (const kw of KEYWORDS) {
      n++;
      for (let page = 0; page < CRAWL.maxPages; page++) {
        const file = pagePath(loc.locality, kw, page);
        const saved = readJson(file);
        if (saved) {
          stats.skipped++;
          if (saved.meta.has_reached_end || saved.products.length === 0) break;
          continue;
        }

        console.log(`[${n}/${total}] ${where} | ${kw} | page ${page}`);
        let body;
        try {
          body = await client.search(kw, page, ctx);
        } catch (e) {
          if (e instanceof RateLimited && cooldowns < CRAWL.maxCooldowns) {
            cooldowns++;
            console.warn(`  rate limited — whole crawl cooling down ${CRAWL.cooldownMs / 1000}s (${cooldowns}/${CRAWL.maxCooldowns})`);
            await sleep(CRAWL.cooldownMs);
            page--; // retry the same page
            continue;
          }
          console.error(`  failed: ${e.message}`);
          stats.failed.push(`${where} | ${kw} | page ${page}`);
          if (e.name === "SecurityRejected" || /refresh limit/.test(e.message)) return stats; // stop the run
          break;
        }

        const products = findProductCards(body).map(extractProduct);
        if (page === 0 && products.length === 0) {
          console.warn("  0 products on page 0 — treating as a soft failure, not saving");
          stats.failed.push(`${where} | ${kw} | page 0 (empty)`);
          break;
        }
        const foreign = [...new Set(products.map((p) => p.store_id).filter((s) => s && !allowed.has(s)))];
        if (foreign.length) {
          console.error(`  products from store(s) ${foreign.join(", ")} not in ${where}'s context — not saving`);
          stats.failed.push(`${where} | ${kw} | page ${page} (wrong store)`);
          break;
        }

        const meta = {
          locality: loc.locality, keyword: kw, page,
          store_id: ctx.storeId, store_ids: ctx.storeIds,
          crawled_at: new Date().toISOString(),
          total_product_count: body.totalProductCount ?? null,
          has_reached_end: body.hasReachedEnd ?? null,
        };
        writeJsonAtomic(file, { meta, products });
        if (page === 0 && CRAWL.sampleKeywords.includes(kw)) {
          writeJsonAtomic(path.join(PATHS.rawSamples, `${slug(where)}__${slug(kw)}__p0.json`), { meta, response: body });
        }
        stats.fetched++;
        console.log(`  ${products.length} products${meta.has_reached_end ? " (end of results)" : ""}`);
        await sleep(between(CRAWL.delayMs));
        if (meta.has_reached_end || products.length === 0) break;
      }
    }
  }
  return stats;
}
