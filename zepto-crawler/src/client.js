
import crypto from "node:crypto";
import path from "node:path";
import { CRAWL, PATHS } from "./config.js";
import { loadSession, waitForFreshSession } from "./session.js";
import { sleep, backoff, appendLog, writeJsonAtomic } from "./util.js";

const BASE = "https://bff-gateway.zepto.com";

export class RateLimited extends Error { name = "RateLimited"; }
export class SecurityRejected extends Error { name = "SecurityRejected"; }
export class RequestFailed extends Error { name = "RequestFailed"; }

export class ZeptoClient {
  constructor() {
    this.session = null;
    this.refreshes = 0;
  }

  async init() {
    this.session = await loadSession();
    return this;
  }

  async refreshSession(reason) {
    if (this.refreshes >= CRAWL.maxSessionRefreshes) {
      throw new RequestFailed(`session refresh limit (${CRAWL.maxSessionRefreshes}) reached; last reason: ${reason}`);
    }
    this.refreshes++;
    this.session = await waitForFreshSession(this.session, `session expired: ${reason} (refresh ${this.refreshes}/${CRAWL.maxSessionRefreshes})`);
  }

  headersFor(storeContext) {
    const id = crypto.randomUUID();
    const h = { ...this.session.headers, request_id: id, requestid: id };
    if (storeContext) {
      // The store headers are what set the delivery location for search (verified: products come
      // back from exactly these stores).
      h.store_id = h.storeid = storeContext.storeId;
      h.store_ids = storeContext.storeIds.join(",");
      h.store_etas = JSON.stringify(storeContext.storeEtas);
    }
    return h;
  }

  async request(pathAndQuery, { storeContext, label } = {}) {
    const url = BASE + pathAndQuery;
    let securityRetried = false;
    let lastProblem = "";

    for (let attempt = 1; attempt <= CRAWL.maxAttempts; attempt++) {
      const t0 = Date.now();
      let status = 0, outcome, wait = backoff(attempt, CRAWL.backoffBaseMs, CRAWL.backoffCapMs);
      try {
        const res = await fetch(url, { headers: this.headersFor(storeContext), signal: AbortSignal.timeout(CRAWL.timeoutMs) });
        status = res.status;
        const text = await res.text();
        const waf = res.headers.get("x-amzn-waf-action");

        if (waf || status === 401) {
          outcome = "session_expired";
          appendLog(PATHS.runLog, { label, status, waf, outcome, ms: Date.now() - t0 });
          await this.refreshSession(waf ? `WAF ${waf} (HTTP ${status})` : "HTTP 401");
          attempt--; // a refresh is not a failed attempt
          continue;
        }
        if (status === 403) {
          outcome = "security_rejected";
          const file = path.join(PATHS.data, "rejections", `${Date.now()}.json`);
          writeJsonAtomic(file, { url, status, headers: Object.fromEntries(res.headers), body: text.slice(0, 5000) });
          appendLog(PATHS.runLog, { label, status, outcome, saved: file, ms: Date.now() - t0 });
          if (securityRetried) throw new SecurityRejected(`HTTP 403 twice for ${label}; response saved to ${file}`);
          securityRetried = true;
          await this.refreshSession("HTTP 403");
          attempt--;
          continue;
        }
        if (status === 429 || status >= 500) {
          outcome = status === 429 ? "rate_limited" : "server_error";
          const ra = Number(res.headers.get("retry-after"));
          if (ra > 0) wait = Math.max(wait, ra * 1000);
          lastProblem = `HTTP ${status}`;
        } else if (!res.ok) {
          appendLog(PATHS.runLog, { label, status, outcome: "client_error", ms: Date.now() - t0 });
          throw new RequestFailed(`HTTP ${status} for ${label}: ${text.slice(0, 200)}`);
        } else {
          try {
            const json = JSON.parse(text);
            appendLog(PATHS.runLog, { label, status, outcome: "ok", ms: Date.now() - t0 });
            return json;
          } catch {
            outcome = "bad_json"; lastProblem = `HTTP ${status} with ${text ? "invalid" : "empty"} body`;
          }
        }
      } catch (e) {
        if (e instanceof RequestFailed || e instanceof SecurityRejected) throw e;
        if (e.name !== "TimeoutError" && e.name !== "TypeError") throw e;
        outcome = e.name === "TimeoutError" ? "timeout" : "network_error";
        lastProblem = e.name === "TimeoutError" ? `timeout after ${CRAWL.timeoutMs / 1000}s` : `network error (${e.cause?.code || e.message})`;
      }

      appendLog(PATHS.runLog, { label, status, outcome, attempt, ms: Date.now() - t0 });
      if (attempt === CRAWL.maxAttempts) break;
      console.warn(`  ${lastProblem} — retry ${attempt}/${CRAWL.maxAttempts - 1} in ${(wait / 1000).toFixed(1)}s`);
      await sleep(wait);
    }
    if (/429/.test(lastProblem)) throw new RateLimited(lastProblem);
    throw new RequestFailed(`${label}: ${lastProblem}`);
  }

  // ---- the endpoints zepto.com calls (same order as when a user changes address) ----
  autocomplete(text) {
    return this.request(`/api/v1/maps/place/autocomplete/?place_name=${encodeURIComponent(text)}`, { label: "autocomplete" });
  }
  placeDetails(placeId) {
    return this.request(`/api/v1/maps/place/details/?place_id=${encodeURIComponent(placeId)}`, { label: "place_details" });
  }
  homePage(lat, lng) {
    return this.request(`/lms/api/v2/get_page?latitude=${lat}&longitude=${lng}&page_type=HOME&version=v2&show_new_eta_banner=true&page_size=3&enforce_platform_type=DESKTOP`, { label: "get_page" });
  }
  search(query, page, storeContext) {
    return this.request(`/search-federator-service/api/v1/search?query=${encodeURIComponent(query)}&mode=SHOW_ALL_RESULTS&pageNumber=${page}`,
      { storeContext, label: `search:${query}:p${page}` });
  }
}
