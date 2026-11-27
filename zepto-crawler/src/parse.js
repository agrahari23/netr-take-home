
const RESULT_WIDGETS = { PRODUCT_GRID: "search", OOS_SEARCH_WIDGET: "out_of_stock_list" };

export function findProductCards(body) {
  const cards = [];
  for (const w of body?.layout ?? []) {
    const section = RESULT_WIDGETS[w?.widgetId];
    if (!section) continue;
    for (const it of w?.data?.resolver?.data?.items ?? []) {
      if (it?.productResponse) cards.push({ ...it, widgetName: w.widgetName, section });
    }
  }
  return cards;
}

const rupees = (paise) => (typeof paise === "number" ? paise / 100 : "");

// No ad marker was found in any response we collected (no sponsor/ad/campaign fields; the
// ads_* and is_fly_wheel_ad fields are always 0/false). We still check every place one could
// appear, and keep the raw signals per product so the rule can be re-checked later.
const AD_RE = /(^|[^a-z])(ad|ads|sponsored|promoted)([^a-z]|$)/i;
function isSponsored(card) {
  const pr = card.productResponse, m = pr.meta || {};
  if (m.is_fly_wheel_ad || pr.productVariant?.meta?.is_fly_wheel_ad) return true;
  if (AD_RE.test(card.widgetName || "")) return true;
  const tags = [...Object.values(m.tagsV2 || {}), ...(m.tags || []), ...Object.values(pr.productCardTags || {}).flat()];
  return tags.some((t) => t && AD_RE.test(`${t.tagType || t.type || ""} ${t.tagName || ""} ${t.tagText || ""}`));
}

export function extractProduct(card) {
  const pr = card.productResponse, m = pr.meta || {};
  return {
    section: card.section,
    product_id: pr.product?.id ?? "",
    variant_id: pr.productVariant?.id ?? "",
    product: [pr.product?.name, pr.productVariant?.formattedPacksize].filter(Boolean).join(" — "),
    brand: pr.product?.brand ?? "",
    sponsored: isSponsored(card) ? "yes" : "no",
    price: rupees(pr.discountedSellingPrice ?? pr.sellingPrice),
    mrp: rupees(pr.mrp),
    in_stock: pr.outOfStock ? "no" : "yes",
    units_available: pr.availableQuantity ?? "",
    store_id: pr.storeId ?? "",
    zepto_position: card.position,
    ad_signals: {
      is_fly_wheel_ad: Boolean(m.is_fly_wheel_ad),
      ads_flywheel_new_position: m.ads_flywheel_new_position ?? 0,
      ads_deboosting_new_position: m.ads_deboosting_new_position ?? 0,
    },
  };
}
