"""Stock tool: sustained outages, by the same agreed rule as the page."""
from typing import Optional

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.ask_service.dtos import Evidence
from app.ask_service.services.tools import scope as sc
from app.metrics_service import services as S
from app.metrics_service.services.common import nice_day


class OutageArgs(BaseModel):
    brand: Optional[str] = Field(None, description="default: our brand")


def get_outages(brand=None) -> Evidence:
    b = sc.brand(sc.load_ref(), brand)
    out = S.outages(b)
    ongoing = [o for o in out.outages if o.ongoing]
    return Evidence(
        tool="get_outages", title="%s sustained out-of-stock" % b, scope="up to %s" % nice_day(out.latest_day),
        columns=["product id", "product", "store", "city", "out from", "last out day", "days", "still out",
                 "out-of-stock sightings", "first-screen appearances while out"],
        rows=[[o.product_id, o.title, "%s (%s)" % (o.store_name, o.store_id), o.city, nice_day(o.start),
               nice_day(o.end), o.days, "yes" if o.ongoing else "no", o.sightings, o.first_screen_hits]
              for o in out.outages],
        notes=["Rule: at least %d days in a row and at least %d sightings, all out of stock. Shorter gaps aren't "
               "listed." % (out.min_days, out.min_sightings),
               "Still out on %s: products %d, stores %d." % (
                   nice_day(out.latest_day), len({o.product_id for o in ongoing}), len({o.store_id for o in ongoing}))]
        + sc.gap_notes(S.meta().days[0], out.latest_day, below_first_screen=True))


TOOLS = [StructuredTool.from_function(get_outages, args_schema=OutageArgs, description=(
    "Products out of stock for a sustained period, by store: since when and whether still out."))]
