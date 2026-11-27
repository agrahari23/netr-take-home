
import { PATHS } from "./config.js";
import { readJson, writeJsonAtomic, slug, sleep } from "./util.js";

export async function resolveLocation(client, loc, { refresh = false } = {}) {
  const cache = readJson(PATHS.locations) ?? {};
  if (!refresh && cache[loc.locality]?.storeContext) return cache[loc.locality];

  const ac = await client.autocomplete(loc.query);
  const pred = ac?.predictions?.[0];
  if (!pred) throw new Error(`no address match for "${loc.query}"`);
  await sleep(800);

  const det = await client.placeDetails(pred.place_id);
  const { lat, lng } = det?.result?.geometry?.location ?? {};
  if (lat == null) throw new Error(`no coordinates for place ${pred.place_id}`);
  await sleep(800);

  const home = await client.homePage(lat, lng);
  const ssr = home?.storeServiceableResponse;
  if (!ssr?.storeId) throw new Error(`get_page returned no storeServiceableResponse for ${loc.locality}`);
  if (ssr.serviceable === false) throw new Error(`${loc.locality} is not serviceable by Zepto`);
  const etaList = home?.pageLayout?.header?.widget?.data?.etaInfo?.etaServiceableInfo ?? [];
  const storeIds = [ssr.storeId, ...(ssr.secondaryStoreIds ?? [])];
  const storeEtas = Object.fromEntries(storeIds.map((id) => [id, etaList.find((e) => e.storeId === id)?.etaInMinutes ?? -1]));

  writeJsonAtomic(`${PATHS.rawSamples}/location/${slug(loc.locality.split(",")[0])}__get_page.json`, home);

  const resolved = {
    locality: loc.locality,
    matched_address: pred.description,
    place_id: pred.place_id,
    lat, lng,
    storeContext: { storeId: ssr.storeId, storeIds, storeEtas },
    resolved_at: new Date().toISOString(),
  };
  cache[loc.locality] = resolved;
  writeJsonAtomic(PATHS.locations, cache);
  return resolved;
}
