"""Reference tools: what is tracked, how far the data can be trusted, and the exact shelf a shopper saw."""
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.ask_service.dtos import Evidence
from app.ask_service.services.tools import scope as sc
from app.ask_service.services.tools.metrics import DAY, NoArgs
from app.metrics_service import services as S
from app.metrics_service.services.common import nice_day, window_text

_SERP_STATUS = {
    "complete": "Fully collected.",
    "partial": "Only the first screen (top 8) was collected; lower positions weren't measured.",
    "empty": "The platform returned no results for this search.",
}


class ShelfArgs(BaseModel):
    store: str = Field(description="store id or exact store name")
    keyword: str
    day: str = Field(pattern=DAY)


def get_catalog() -> Evidence:
    sc.load_ref()
    m = S.meta()
    rows = [["keyword", k.keyword, "%d monthly searches" % k.monthly_searches] for k in m.keywords]
    rows += [["store", "%s (%s)" % (s.name, s.store_id), s.city] for s in m.stores]
    rows += [["brand", b, "ours" if b == m.brand else "competitor"] for b in m.brands]
    return Evidence(
        tool="get_catalog", title="What we track", scope=window_text(m.days[0], m.days[-1]),
        columns=["type", "name", "detail"], rows=rows,
        notes=["%d keywords, %d stores, %d cities, %d brands, %d days." % (
            len(m.keywords), len(m.stores), len(m.cities), len(m.brands), len(m.days)),
            "%s: %s" % (m.metric_name, m.metric_definition)])


def get_data_quality() -> Evidence:
    q = S.quality()
    return Evidence(
        tool="get_data_quality", title="Data quality", scope="latest checks",
        columns=["day", "complete", "first screen only", "no results", "failed", "not crawled yet"],
        rows=[[nice_day(d.day), d.complete, d.partial, d.empty, d.failed, d.pending] for d in q.coverage_by_day],
        notes=["Verdict: %s." % (q.verdict or "checks haven't run").replace("_", " "),
               "%d stores, duplicates counted once." % q.stores_total] + [n.text for n in q.notes])


def get_shelf(store, keyword, day) -> Evidence:
    s = sc.resolve(keyword, None, store)
    if not s.filters.store_id or not s.filters.keyword:
        raise sc.ToolInputError("give one store and one keyword")
    sc.check(s.ref.day, day)
    out = S.serp(s.filters.store_id, s.filters.keyword, day)
    return Evidence(
        tool="get_shelf", title="What a shopper saw", scope="%s, %s" % (s.place, nice_day(day)),
        columns=["position", "product id", "product", "brand", "price (rupees)", "in stock", "sponsored"],
        rows=[[r.position, r.product_id, r.title, r.brand, r.price, "yes" if r.in_stock else "no",
               "yes" if r.sponsored else "no"] for r in out.results],
        must_say=s.notes, notes=s.notes + [_SERP_STATUS.get(out.status, "This search was not measured.")])


TOOLS = [
    StructuredTool.from_function(get_shelf, args_schema=ShelfArgs, description=(
        "The exact ranked product list for one store, keyword and day.")),
    StructuredTool.from_function(get_catalog, args_schema=NoArgs, description=(
        "Tracked keywords (with monthly searches), stores, cities, brands, dates, and how the share is defined.")),
    StructuredTool.from_function(get_data_quality, args_schema=NoArgs, description=(
        "Whether the data can be trusted: the checks' verdict, gaps by day and duplicate stores.")),
]
