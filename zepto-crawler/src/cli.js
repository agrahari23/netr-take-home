
import { ZeptoClient } from "./client.js";
import { resolveLocation } from "./locations.js";
import { crawl } from "./crawl.js";
import { buildCsv } from "./csv.js";
import { LOCALITIES } from "./config.js";

const cmd = process.argv[2] || "crawl";

process.on("SIGINT", () => {
  console.log("\nstopped — everything saved so far is kept; run again to resume.");
  process.exit(130);
});

if (cmd === "locate") {
  const client = await new ZeptoClient().init();
  for (const loc of LOCALITIES) {
    const r = await resolveLocation(client, loc, { refresh: process.argv.includes("--refresh") });
    console.log(`${loc.locality}\n  -> ${r.matched_address}\n  -> ${r.lat}, ${r.lng}\n  -> stores ${r.storeContext.storeIds.join(", ")} etas ${JSON.stringify(r.storeContext.storeEtas)}`);
  }
} else if (cmd === "crawl") {
  const client = await new ZeptoClient().init();
  const stats = await crawl(client);
  console.log(`\ncrawl pass: ${stats.fetched} fetched, ${stats.skipped} already on disk, ${stats.failed.length} failed, ${client.refreshes} session refresh(es)`);
  if (stats.failed.length) console.log("  run again to retry:\n   - " + stats.failed.join("\n   - "));
  await buildCsv();
  process.exitCode = stats.failed.length ? 1 : 0;
} else if (cmd === "csv") {
  await buildCsv();
} else {
  console.log("usage: node src/cli.js locate [--refresh] | crawl | csv");
}
