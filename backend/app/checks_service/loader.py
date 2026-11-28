"""Load the crawl into memory once; every check reads from this snapshot."""
from collections import defaultdict
from typing import Dict, Tuple

from sqlalchemy import select

from app.config.db import session_scope
from app.models import CrawlJob, SerpResult, Store

Key = Tuple[str, str, str]           # store, keyword, day
JobKey = Tuple[str, str, str, int]   # store, keyword, day, page


def load():
    """Returns (jobs by JobKey, stores by id, result rows by Key)."""
    with session_scope() as s:
        jobs: Dict[JobKey, CrawlJob] = {(j.store_id, j.keyword, j.day, j.page): j
                                        for j in s.execute(select(CrawlJob)).scalars()}
        stores: Dict[str, Store] = {st.store_id: st for st in s.execute(select(Store)).scalars()}
        rows: Dict[Key, list] = defaultdict(list)
        for r in s.execute(select(SerpResult)).scalars():
            rows[(r.store_id, r.keyword, r.day)].append(r)
    return jobs, stores, rows
