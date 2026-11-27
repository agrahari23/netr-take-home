import fs from "node:fs";
import path from "node:path";

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
export const between = ([lo, hi]) => lo + Math.random() * (hi - lo);
export const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

// Exponential backoff with jitter: random wait in [exp/2, exp], exp = base * 2^(attempt-1), capped.
export function backoff(attempt, baseMs, capMs) {
  const exp = Math.min(capMs, baseMs * 2 ** (attempt - 1));
  return exp / 2 + Math.random() * (exp / 2);
}

// Write to .tmp then rename: a kill mid-write never leaves a half file that looks complete.
export function writeJsonAtomic(file, obj) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(`${file}.tmp`, JSON.stringify(obj, null, 2));
  fs.renameSync(`${file}.tmp`, file);
}

export function readJson(file) {
  if (!fs.existsSync(file)) return null;
  try { return JSON.parse(fs.readFileSync(file, "utf8")); }
  catch { return null; } // corrupt -> treat as missing
}

export function appendLog(file, entry) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.appendFileSync(file, JSON.stringify({ at: new Date().toISOString(), ...entry }) + "\n");
}
