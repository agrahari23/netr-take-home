"""Meta, data quality and SERP drill-down."""
from app.metrics_service import dtos as D
from app.metrics_service import repos as R
from app.config.thresholds import METRIC_DEFINITION, METRIC_NAME
from app.metrics_service.services.common import BRAND


def meta() -> D.MetaOut:
    ds = R.days()
    return D.MetaOut(
        metric_name=METRIC_NAME, metric_definition=METRIC_DEFINITION, brand=BRAND, brands=R.brands(), days=ds, latest_day=ds[-1] if ds else None,
        stores=[D.StoreOut(**{k: s[k] for k in ("store_id", "name", "city")}) for s in R.stores()],
        duplicate_stores=R.duplicate_stores(), cities=R.cities(),
        keywords=[D.KeywordOut(keyword=k, monthly_searches=v) for k, v in R.keywords().items()])


def quality() -> D.QualityOut:
    run = R.latest_check_run()
    cov = [D.DayCoverage(**r) for r in R.coverage_by_day()]
    if not run:
        return D.QualityOut(check_run_id=None, checked_at=None, verdict=None, checks=[], coverage_by_day=cov)
    return D.QualityOut(check_run_id=run["check_run_id"], checked_at=run["finished_at"], verdict=run["verdict"],
                        checks=[D.CheckItem(**c) for c in R.check_results(run["check_run_id"])],
                        coverage_by_day=cov)


def serp(store_id: str, keyword: str, day: str) -> D.SerpOut:
    r = R.serp(store_id, keyword, day)
    return D.SerpOut(store_id=store_id, keyword=keyword, day=day, status=r["status"], total=r["total"],
                     results=[D.SerpRow(**x) for x in r["results"]])
