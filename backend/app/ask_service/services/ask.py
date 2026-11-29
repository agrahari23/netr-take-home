"""The ask use case: guard the input, recall this chat, run the agent, remember the result."""
import logging
import time
from typing import Callable, List

from app.ask_service import dtos as D
from app.ask_service.services.agent import Result, run_agent
from app.ask_service.services.followups import followups
from app.ask_service.services.guardrails import blocked_reason
from app.ask_service.services.llm import ChatModel
from app.ask_service.services.memory import ChatMemory, Turn

log = logging.getLogger("ask")


class AskService:
    def __init__(self, model_factory: Callable[[], ChatModel], memory: ChatMemory):
        self._model_factory, self._memory = model_factory, memory

    def ask(self, req: D.AskIn) -> D.AskOut:
        started = time.monotonic()
        session_id, history, expired = self._memory.open(req.session_id)
        blocked = blocked_reason(req.question)
        if blocked:     # never reaches the model, and never becomes part of the chat it sees later
            return D.AskOut(session_id=session_id, status="blocked", answer=blocked, memory_expired=expired)
        result = run_agent(self._model_factory(), req.question, history)
        if result.status in ("answered", "declined"):
            self._memory.add(session_id, req.question, result.answer)
        # Not the question itself: it's the user's text, and logs outlive the chat.
        log.info("ask status=%s tools=%s ms=%d", result.status, [e.tool for e in result.evidence],
                 1000 * (time.monotonic() - started))
        return D.AskOut(session_id=session_id, status=result.status, answer=result.answer,
                        evidence=result.evidence, memory_expired=expired,
                        suggestions=self._suggest(req.question, result, history))

    @staticmethod
    def _suggest(question: str, result: Result, history: List[Turn]) -> List[str]:
        if not result.can_follow_up:
            return []
        try:
            return [f.question for f in followups(question, result.lookups, [t.question for t in history])]
        except Exception:       # suggestions are a nice extra: a bug here must never cost the reader their answer
            log.exception("couldn't build suggestions")
            return []

    def reset(self, session_id: str) -> None:
        self._memory.clear(session_id)
