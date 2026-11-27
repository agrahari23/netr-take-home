
import { SESSION } from "./config.js";
import { sleep } from "./util.js";

const DROP = /^(host|content-length|connection|request_id|requestid|store_id|storeid|store_ids|store_etas|x-page-type|:.*)$/i;

function readSessionFile() {
  if (!fs.existsSync(SESSION.file)) return null;
  const txt = fs.readFileSync(SESSION.file, "utf8");
  const m = txt.match(/"headers"\s*:\s*(\{[\s\S]*?\})\s*,\s*"(body|method)"/);
  if (!m) return null;
  const all = JSON.parse(m[1]);
  if (!/aws-waf-token=/.test(all.cookie || "")) return null;
  return {
    loaded_at: new Date().toISOString(),
    file_mtime: fs.statSync(SESSION.file).mtimeMs,
    headers: Object.fromEntries(Object.entries(all).filter(([k]) => !DROP.test(k))),
  };
}

export async function loadSession() {
  return readSessionFile() ?? waitForFreshSession(null, "no session yet");
}

// Pause until session.txt is replaced with a newer, valid paste.
export async function waitForFreshSession(previous, reason) {
  const since = previous?.file_mtime ?? 0;
  console.warn(`\n[session] ${reason}.`);
  console.warn(`[session] On zepto.com: DevTools > Network > any bff-gateway request > Copy > "Copy as fetch (Node.js)",`);
  console.warn(`[session] paste it into ${SESSION.file} and save. Waiting up to ${SESSION.waitMinutes} min (Ctrl+C to stop; progress is kept)…`);
  const deadline = Date.now() + SESSION.waitMinutes * 60000;
  while (Date.now() < deadline) {
    if (fs.existsSync(SESSION.file) && fs.statSync(SESSION.file).mtimeMs > since) {
      const s = readSessionFile();
      if (s) { console.warn("[session] fresh session picked up — continuing\n"); return s; }
    }
    await sleep(2000);
  }
  throw new Error(`no fresh session within ${SESSION.waitMinutes} min`);
}
