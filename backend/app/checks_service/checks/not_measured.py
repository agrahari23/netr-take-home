"""Check 6: things the source simply doesn't provide. Stated, so nobody reads them as zero."""
from app.checks_service.report import Report


def not_measured(rep: Report):
    rep.add("not_measured", "warn", "units available: the API only gives in_stock true/false, so stock depth is NOT measured")
    rep.add("not_measured", "warn", "sales, clicks, ad spend: not in the data; visibility is a proxy, not revenue")
