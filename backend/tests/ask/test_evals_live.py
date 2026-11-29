"""The same eval set against the configured model (the LLM_ settings in .env). Off by default: it needs a key and uses quota.

    cd backend && RUN_LIVE_EVALS=1 python -m pytest tests/ask/test_evals_live.py -v --tb=short

A usage limit says nothing about the answers, so it's never reported as a failed eval: short limits are waited
out, and a long one (such as a daily quota) stops the run. Don't run two at once: they share the same limit.
Only the made-up fixture data is sent to the provider. Pauses between cases: set LIVE_EVAL_PAUSE_S (default 5).
"""
import logging
import os
import re
import time

import pytest

from app.ask_service.dtos import AskIn
from app.ask_service.services import AskService, ChatMemory, build_model
from app.ask_service.services.errors import ModelBusy
from app.ask_service.services.guardrails.text import visible_text
from app.ask_service.services.llm import ChatModel
from app.config.llm import llm_settings
from tests.ask.eval_cases import CASES
from tests.ask.worlds import build

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_EVALS") != "1" or bool(llm_settings().missing()),
    reason="live evals need RUN_LIVE_EVALS=1 and the LLM_ settings")


MAX_WAIT_S = 120        # longer than this isn't a per-minute limit
MAX_WAITS = 5


def ask_when_allowed(service, req):
    for _ in range(MAX_WAITS):
        try:
            return service.ask(req)
        except ModelBusy as e:
            wait = 60 if e.retry_after is None else e.retry_after
            if wait > MAX_WAIT_S:
                pytest.exit("Stopped: the provider's usage limit needs a %d-minute wait. This is not a failed eval."
                            % (wait // 60 + 1), returncode=3)
            time.sleep(wait + 1)
    pytest.exit("Stopped: still over the provider's usage limit after %d waits. This is not a failed eval."
                % MAX_WAITS, returncode=3)


class Recorder(ChatModel):
    """The real model, keeping what it said, so a failure shows its lookups and any rejected drafts."""

    def __init__(self, log):
        self._model, self._log = build_model(), log

    def reply(self, messages, tools, tool_choice):
        out = self._model.reply(messages, tools, tool_choice)
        self._log += ["call %s %s" % (c["name"], c["args"]) for c in out.tool_calls]
        if out.content and not out.tool_calls:
            self._log.append("draft %s" % ascii(out.content))      # ascii: shows look-alike characters
        return out


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_live(case, caplog):
    caplog.set_level(logging.WARNING, logger="ask")
    said = []
    time.sleep(float(os.getenv("LIVE_EVAL_PAUSE_S", "5")))     # stay under per-minute token limits
    with build(case.world):
        service, session, out = AskService(lambda: Recorder(said), ChatMemory()), None, None
        for q in case.turns:
            out = ask_when_allowed(service, AskIn(question=q, session_id=session))
            session = out.session_id
    used = [e.tool for e in out.evidence]
    rejected = [r.getMessage() for r in caplog.records if r.name == "ask"]
    detail = "\nstatus=%s tools=%s\nanswer: %s\n%s" % (out.status, used, out.answer, "\n".join(said + rejected))
    assert out.status == case.status, detail
    assert not case.tools or set(used) & set(case.tools), detail
    shown = visible_text(out.answer)
    for p in case.must:
        assert re.search(p, shown, re.I | re.S), "missing %r%s" % (p, detail)
    for p in case.never:
        assert not re.search(p, shown, re.I | re.S), "must not say %r%s" % (p, detail)
