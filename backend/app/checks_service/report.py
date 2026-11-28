"""Collects check results for one run and prints them as they come in."""
from typing import List, Optional


class Report:
    def __init__(self, quiet: bool = False):
        self.items: List[dict] = []
        self.quiet = quiet

    def add(self, check: str, status: str, detail: str, scope: Optional[str] = None):
        assert status in ("pass", "warn", "fail"), status
        self.items.append({"check_name": check, "status": status, "detail": detail, "scope": scope})
        if not self.quiet:
            print("  [%s] %-17s %s%s" % (status.upper(), check, (scope + ": ") if scope else "", detail))
