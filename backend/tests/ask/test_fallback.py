"""The backup key: used only for usage limits, and never to hide a setup mistake."""
import httpx
import pytest
from langchain_core.messages import HumanMessage

from app.ask_service.services.agent import run_agent
from app.ask_service.services.errors import ModelBusy, ModelTimeout, ModelUnavailable, NotConfigured
from app.ask_service.services.llm import build_model
from app.ask_service.services.llm.fallback import FallbackModel
from app.ask_service.services.llm.langchain_model import LangChainModel
from app.config.llm import LLMSettings
from tests.ask.scripted import ScriptedModel, calls, say
from tests.ask.worlds import build


class FakeTime:
    def __init__(self):
        self.now, self.slept = 0.0, []

    def clock(self):
        return self.now

    def sleep(self, s):
        self.slept.append(s)
        self.now += s


def pair(first, second):
    """(fallback model, key 1's model, key 2's model, fake time)"""
    t, a, b = FakeTime(), ScriptedModel(*first), ScriptedModel(*second)
    return FallbackModel([a, b], clock=t.clock), a, b, t


def reply(model):
    return model.reply([HumanMessage("hi")], [], "auto").content


def test_the_backup_is_not_used_while_the_first_key_works():
    m, a, b, _ = pair([say("one"), say("two")], [])
    assert (reply(m), reply(m)) == ("one", "two")
    assert (len(a.seen), len(b.seen)) == (2, 0)


def test_switches_at_once_then_returns_to_the_first_key_when_its_wait_is_over():
    m, a, b, t = pair([ModelBusy(30), say("first again")], [say("backup"), say("backup again")])
    assert reply(m) == "backup" and t.slept == []
    t.now = 29
    assert reply(m) == "backup again" and len(a.seen) == 1      # key 1 isn't asked again before its 30s are up
    t.now = 30
    assert reply(m) == "first again"


def test_both_limited_reports_the_shorter_wait_left():
    m, a, b, t = pair([ModelBusy(50)], [ModelBusy(20)])
    with pytest.raises(ModelBusy) as e:
        reply(m)
    assert e.value.retry_after == 20
    t.now = 5.5
    with pytest.raises(ModelBusy) as e:
        reply(m)
    assert e.value.retry_after == 15                            # 20 - 5.5 = 14.5, rounded up
    assert (len(a.seen), len(b.seen)) == (1, 1)                 # neither key was asked again


def test_a_limit_without_a_wait_time_is_not_guessed():
    m, *_ = pair([ModelBusy()], [ModelBusy()])
    with pytest.raises(ModelBusy) as e:
        reply(m)
    assert e.value.retry_after is None


def test_a_wrong_first_key_is_reported_not_hidden():
    m, _, b, _ = pair([NotConfigured()], [say("backup")])
    with pytest.raises(NotConfigured):
        reply(m)
    assert b.seen == []


def test_a_wrong_backup_key_falls_back_to_waiting_for_the_first():
    m, _, b, t = pair([ModelBusy(10), ModelBusy(10)], [NotConfigured()])
    for start in (0, 10):
        t.now = start
        with pytest.raises(ModelBusy) as e:
            reply(m)
        assert e.value.retry_after == 10
    assert len(b.seen) == 1                                     # not tried again for this question


@pytest.mark.parametrize("error", [ModelTimeout, ModelUnavailable])
def test_other_failures_do_not_switch_keys(error):
    m, _, b, _ = pair([error()], [say("backup")])
    with pytest.raises(error):
        reply(m)
    assert b.seen == []


def test_a_question_can_start_on_one_key_and_finish_on_the_other():
    good = "We held 30% of first-screen slots (top 8) on Nov 6."        # worked out in eval_cases
    with build("story"):
        # Key 1 does the lookup, then is limited for 40s. Key 2 is limited for 5s, then writes the answer.
        m, a, b, t = pair([calls(("get_share", {})), ModelBusy(40)], [ModelBusy(5), say(good)])
        r = run_agent(m, "How did we do?", [], clock=t.clock, sleep=t.sleep)
    assert (r.status, r.answer, t.slept) == ("answered", good, [5])


# ================================================================== setup

def settings(backup):
    return LLMSettings("groq", "test-model", "key-one", "https://fake.test", backup)


@pytest.mark.parametrize("backup", ["", "key-one"])
def test_no_backup_or_the_same_key_twice_means_one_model(backup):
    assert isinstance(build_model(settings(backup)), LangChainModel)


def test_each_key_is_really_sent_to_the_provider():
    """Through the real Groq client: 429 for key one, then the same request with key two."""
    sent = []

    def handler(request):
        sent.append((request.headers["authorization"], request.content))
        if request.headers["authorization"] == "Bearer key-one":
            return httpx.Response(429, json={}, headers={"retry-after": "9"})
        return httpx.Response(200, json={
            "id": "1", "object": "chat.completion", "created": 1, "model": "test-model",
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "hello"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})

    model = build_model(settings("key-two"))
    for m in model._models:
        m._llm.client._client._client = httpx.Client(transport=httpx.MockTransport(handler))
    assert reply_with_tools(model) == "hello"
    assert [auth for auth, _ in sent] == ["Bearer key-one", "Bearer key-two"]
    assert sent[0][1] == sent[1][1]


def reply_with_tools(model):
    from app.ask_service.services.tools import decline_tool
    return model.reply([HumanMessage("hi")], [decline_tool()], "auto").content
