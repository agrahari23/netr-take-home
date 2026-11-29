"""Use a backup key when the first one reaches its usage limit.

One of these is made per question, so it remembers which key is limited only while that question is answered.
Every key uses the same provider and model, so switching part-way through a question is safe.
"""
import logging
import math
import time
from typing import Callable, List

from app.ask_service.services.errors import ModelBusy, NotConfigured
from app.ask_service.services.llm.base import ChatModel

log = logging.getLogger("ask")

_NOT_THIS_QUESTION = math.inf


class FallbackModel(ChatModel):
    def __init__(self, models: List[ChatModel], clock: Callable[[], float] = time.monotonic):
        self._models, self._clock = models, clock
        self._ready_at = [0.0] * len(models)

    def reply(self, messages, tools, tool_choice):
        for i, model in enumerate(self._models):
            if self._clock() < self._ready_at[i]:
                continue
            try:
                return model.reply(messages, tools, tool_choice)
            except ModelBusy as e:
                # No wait time given: don't guess one, just leave this key alone for the rest of the question.
                self._ready_at[i] = _NOT_THIS_QUESTION if e.retry_after is None else self._clock() + e.retry_after
                log.info("key %d is over its usage limit", i + 1)
            except NotConfigured:
                if i == 0:      # a wrong first key is a setup mistake: report it, don't hide it behind the backup
                    raise
                self._ready_at[i] = _NOT_THIS_QUESTION
                log.error("key %d was refused by the provider: check LLM_API_KEY%d", i + 1, i + 1)

        soonest = min(self._ready_at)
        raise ModelBusy(None if soonest == _NOT_THIS_QUESTION else max(0, math.ceil(soonest - self._clock())))
