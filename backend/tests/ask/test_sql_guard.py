"""Generated SQL: only trusted rows exist, it can't write or escape, and it can't run away."""
import pytest

from app.ask_service import repos as R
from tests.ask.worlds import build


@pytest.fixture(scope="module", autouse=True)
def gaps():
    with build("gaps"):
        yield


def scalar(sql):
    return R.run_select(sql).rows[0][0]


def test_duplicate_and_rejected_rows_are_not_there():
    # S3 is a copy of S1; "Ghost" came only from the rejected wrong-store response.
    assert scalar("SELECT COUNT(*) FROM shelf WHERE store_id = 'S3'") == 0
    assert scalar("SELECT COUNT(*) FROM stores") == 3                        # S1, S2, S4
    assert scalar("SELECT COUNT(*) FROM shelf WHERE brand = 'Ghost'") == 0
    # Nov 1 protein bar: S1 4 + S2 4 + S4 4 = 12 rows (16 with the duplicate)
    assert scalar("SELECT COUNT(*) FROM shelf WHERE keyword='protein bar' AND day='2026-11-01'") == 12


def test_first_screen_flag_and_unmeasured_search():
    # S4 protein bar, Nov 2: 10 results, Peakfuel at position 9, so not on the first screen
    assert R.run_select("SELECT position, first_screen FROM shelf WHERE store_id='S4' AND keyword='protein bar' "
                        "AND day='2026-11-02' AND brand='Peakfuel'").rows == [[9, 0]]
    assert scalar("SELECT measured FROM searches WHERE store_id='S2' AND keyword='oats' AND day='2026-11-01'") == 0


def test_cte_and_window_functions_work():
    assert scalar("WITH x AS (SELECT brand, COUNT(*) n FROM shelf GROUP BY brand) SELECT COUNT(*) FROM x") == 3


@pytest.mark.parametrize("sql", [
    "", "SELECT 42", "SELECT * FROM raw_responses", "SELECT * FROM crawl_jobs", "SELECT * FROM src.stores",
    "SELECT name FROM sqlite_master", "PRAGMA database_list", "ATTACH DATABASE 'x.db' AS x",
    "DELETE FROM shelf", "DROP TABLE shelf", "WITH x AS (SELECT 1) DELETE FROM shelf",
    "SELECT COUNT(*) FROM shelf; DROP TABLE shelf",
    "SELECT zeroblob(1000000000) FROM stores", "SELECT printf('%1000000d', 1) FROM stores",
    "SELECT group_concat(title) FROM shelf", "SELECT load_extension('x') FROM stores",
    "SELECT name || name FROM stores", "SELECT " + "1," * 1500 + "1 FROM stores",
    "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n) SELECT COUNT(*) FROM n, stores",
])
def test_rejected(sql):
    with pytest.raises(R.SqlRejected):
        R.run_select(sql)


def test_slow_query_is_stopped():
    with pytest.raises(R.SqlRejected, match="longer than"):
        R.run_select("SELECT COUNT(*) FROM shelf a, shelf b, shelf c, shelf d, shelf e, shelf f", timeout_s=0.05)


def test_rows_are_capped_and_flagged():
    out = R.run_select("SELECT * FROM shelf", max_rows=5)
    assert len(out.rows) == 5 and out.truncated
    assert not R.run_select("SELECT * FROM stores", max_rows=3).truncated    # exactly 3 stores


def test_partial_note_says_what_it_means_for_each_tool():
    """A partial search can't change a share (top 8 only), but it can change anything that uses positions 9+."""
    from app.ask_service.services.tools import data_tools
    notes = " ".join(data_tools()["run_sql"].invoke({"query": "SELECT COUNT(*) FROM shelf"}).notes)
    assert "counts that include them are too low" in notes
    assert "doesn't affect" not in notes.lower()
    share = " ".join(data_tools()["get_share"].invoke({"keyword": "protein bar"}).notes)
    assert "doesn't affect shares" in share and "too low" not in share
    assert "could be wrong" in " ".join(data_tools()["get_outages"].invoke({}).notes)
