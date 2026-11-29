"""One question: look data up with tools, draft an answer, check it, then show it or withhold it.

    look up (the first step MUST call a tool) -> draft -> check every number -> show
                                                              \\-> one correction -> check -> show or withhold
"""
import json
import logging
import time
from typing import Callable, Dict, List, NamedTuple, Optional, Tuple

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import StructuredTool
from pydantic import ValidationError

from app.ask_service.dtos import Evidence
from app.ask_service.services.errors import BadToolCall, ModelBusy, ModelTimeout, ModelUnavailable, NoData
from app.ask_service.services.dates import date_hint
from app.ask_service.services.followups import Lookup
from app.ask_service.services.guardrails import check_answer, plain_text
from app.ask_service.services.llm import ChatModel
from app.ask_service.services.memory import Turn
from app.ask_service.services.prompt import system_prompt
from app.ask_service.services.tools import (DECLINE_TOOL, QUALITY_TOOL, ToolInputError, data_tools, decline_text,
                                            decline_tool)
from app.config.ask import LLM_RETRY_PAUSE_S, MAX_STEPS, MAX_TOOL_CALLS_PER_STEP, TURN_DEADLINE_S
from app.metrics_service import repos as MR
from app.metrics_service import services as S

log = logging.getLogger("ask")

_TRUSTED = ("trusted", "trusted_with_gaps")
UNVERIFIED_TEXT = ("I couldn't confirm that every number in my answer matches the data, so I'm not showing it. "
                   "Here's the data I looked up.")
NOTHING_FOUND_TEXT = "I couldn't work out how to look that up. Try naming a keyword, city, store or dates."
UNTRUSTED_TEXT = ("The latest data hasn't passed its checks, so I'm not giving numbers from it. "
                  "Here's what the checks found.")


class Result(NamedTuple):
    status: str
    answer: str
    evidence: List[Evidence]
    lookups: Tuple[Lookup, ...] = ()    # what suggestions are based on
    can_follow_up: bool = True          # False when the data can't be trusted: there's nothing safe to ask next


def _run_tool(tools: Dict[str, StructuredTool], call: dict) -> Tuple[str, Optional[Evidence]]:
    """(message for the model, evidence or None). Bad calls come back as errors the model can fix."""
    name = call["name"]
    if name == DECLINE_TOOL:
        try:
            return decline_text(call["args"].get("reason", "")), None
        except KeyError:
            return json.dumps({"error": "unknown reason"}), None
    if name not in tools:
        return json.dumps({"error": "no tool called %s" % name}), None
    try:
        ev = tools[name].invoke(call["args"])
    except ToolInputError as e:
        return json.dumps({"error": str(e)}), None
    except ValidationError as e:
        problems = ["%s: %s" % (".".join(map(str, x["loc"])), x["msg"]) for x in e.errors()]
        return json.dumps({"error": "; ".join(problems)}), None
    return ev.model_dump_json(exclude={"tool", "sql"}, exclude_defaults=True), ev


def _with_required_notes(answer: str, evidence: List[Evidence]) -> str:
    """Add what the reader must know, word for word, e.g. that they asked about a duplicate store. A live model gave
    the right number but left that out. Notes come from our code, so they need no check."""
    missing = [n for n in dict.fromkeys(n for e in evidence for n in e.must_say) if n not in answer]
    return "\n\n".join([answer] + missing)


def _reply(model: ChatModel, messages, offered, choice: str, deadline: float, clock, sleep) -> AIMessage:
    """One model step. Waits out a usage limit if that fits before the deadline; retries an outage once.
    Waiting isn't a step: the model hasn't had its turn yet."""
    retried = False
    while True:
        if clock() > deadline:
            raise ModelTimeout()
        try:
            return model.reply(messages, offered, choice)
        except ModelBusy as e:
            if e.retry_after is None:
                raise
            wait = max(1, e.retry_after)
            if clock() + wait > deadline:
                raise
            log.info("usage limit: waiting %ds", wait)
            sleep(wait)
        except ModelUnavailable:
            if retried:
                raise
            retried = True
            sleep(LLM_RETRY_PAUSE_S)


def run_agent(model: ChatModel, question: str, history: List[Turn],
              clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep) -> Result:
    days = MR.days()
    if not days:
        raise NoData()
    tools = data_tools()
    if S.quality().verdict not in _TRUSTED:     # like the page: no numbers, only what's wrong with the data
        return Result("declined", UNTRUSTED_TEXT, [tools[QUALITY_TOOL].invoke({})], can_follow_up=False)
    offered = list(tools.values()) + [decline_tool()]

    messages = [SystemMessage(system_prompt())]
    for t in history:
        messages += [HumanMessage(t.question), AIMessage(t.answer)]
    messages.append(HumanMessage(("%s\n%s" % (question, date_hint(question, days))).strip()))

    evidence: List[Evidence] = []
    lookups: List[Lookup] = []
    corrected = False
    deadline = clock() + TURN_DEADLINE_S
    for step in range(MAX_STEPS):
        last = step == MAX_STEPS - 1
        choice = "any" if not evidence else "none" if last else "auto"
        try:
            reply = _reply(model, messages, offered, choice, deadline, clock, sleep)
        except BadToolCall:
            messages.append(HumanMessage("That tool call wasn't valid. Try again, following the tool's schema."))
            continue

        calls = reply.tool_calls[:MAX_TOOL_CALLS_PER_STEP]
        if calls:
            if len(calls) == 1 and calls[0]["name"] == DECLINE_TOOL:
                text, _ = _run_tool(tools, calls[0])
                if not text.startswith("{"):
                    return Result("declined", text, evidence, (*lookups, Lookup(DECLINE_TOOL, calls[0]["args"], None)))
            # Rebuilt from the calls we run: the API needs exactly one result for each call in the message.
            messages.append(AIMessage(content="", tool_calls=calls))
            for call in calls:
                text, ev = _run_tool(tools, call)
                if ev:
                    evidence.append(ev)
                    lookups.append(Lookup(call["name"], call["args"], ev))
                log.info("tool=%s ok=%s", call["name"], ev is not None)
                messages.append(ToolMessage(text, tool_call_id=call["id"]))
            continue
        if reply.invalid_tool_calls:
            messages.append(HumanMessage("That tool call wasn't valid JSON. Try again."))
            continue

        draft = plain_text(reply.content) if isinstance(reply.content, str) else ""
        problems = check_answer(draft, evidence, (days[0], days[-1]))
        if not problems:
            return Result("answered", _with_required_notes(draft, evidence), evidence, tuple(lookups))
        log.warning("draft failed the answer check: %s", problems)
        if corrected:
            break
        corrected = True
        messages += [AIMessage(draft or "(empty)"), HumanMessage(
            "Your draft was checked against the data and can't be shown:\n- %s\n"
            "Look up what's missing, or rewrite it using only figures exactly as the tools returned them. "
            "Reply with the new answer only." % "\n- ".join(problems))]
    return Result("unverified", UNVERIFIED_TEXT if evidence else NOTHING_FOUND_TEXT, evidence, tuple(lookups))
