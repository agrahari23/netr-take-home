"""Model settings, and every provider against a fake HTTP server. No network, no real key."""
import json

import httpx
import pytest
from langchain_core.messages import HumanMessage

from app.ask_service.services import errors as E
from app.ask_service.services.llm import build_model, factory
from app.ask_service.services.llm.langchain_model import LangChainModel
from app.ask_service.services.llm.providers import PROVIDERS
from app.ask_service.services.tools import data_tools, decline_tool
from app.config.llm import LLMSettings, llm_settings

NAMES = ("LLM_PROVIDER", "LLM_MODEL", "LLM_API_KEY", "LLM_BASE_URL", "LLM_API_KEY2")
SDK_CLIENT = {"groq": "Groq", "openai": "OpenAI"}


def settings(**kw):
    return LLMSettings(**{"provider": "groq", "model": "test-model", "api_key": "test-key", "base_url": "", **kw})


# ================================================================== settings

def test_settings_come_from_the_generic_variables(monkeypatch):
    for name, value in zip(NAMES, (" Groq ", "some/model", "k", "https://example.test", "k2")):
        monkeypatch.setenv(name, value)
    assert llm_settings() == LLMSettings("groq", "some/model", "k", "https://example.test", "k2")


def test_old_vendor_variables_are_ignored(monkeypatch):
    for name in NAMES:
        monkeypatch.setenv(name, "")
    monkeypatch.setenv("GROQ_API_KEY", "old")
    with pytest.raises(E.NotConfigured, match="LLM_PROVIDER, LLM_MODEL, LLM_API_KEY"):
        build_model()


def test_the_keys_are_not_in_the_repr():
    assert "s3cret" not in repr(settings(api_key="s3cret", backup_api_key="s3cret2"))


@pytest.mark.parametrize("change, message", [
    ({"api_key": ""}, "add LLM_API_KEY in"), ({"model": ""}, "add LLM_MODEL in"),
    ({"provider": "nope"}, "Use one of: groq, openai"),
    ({"base_url": "api.example.test"}, "LLM_BASE_URL"), ({"base_url": "file:///etc/passwd"}, "LLM_BASE_URL"),
])
def test_bad_settings_name_the_variable(change, message):
    with pytest.raises(E.NotConfigured, match=message):
        build_model(settings(**change))


def test_missing_package_says_what_to_install(monkeypatch):
    def not_installed(s):
        raise ImportError("no module")
    monkeypatch.setitem(factory.PROVIDERS, "groq", not_installed)
    with pytest.raises(E.NotConfigured, match="pip install langchain-groq"):
        build_model(settings())


@pytest.mark.parametrize("base_url, expected", [
    ("", "https://api.groq.com/openai/v1/chat/completions"),
    ("https://proxy.test", "https://proxy.test/openai/v1/chat/completions"),
    ("https://proxy.test/openai/v1/", "https://proxy.test/openai/v1/chat/completions"),     # not doubled
])
def test_groq_address_ignores_the_sdk_variable(monkeypatch, base_url, expected):
    monkeypatch.setenv("GROQ_BASE_URL", "https://leftover.test")
    monkeypatch.setenv("GROQ_API_BASE", "https://leftover.test")
    sdk_client = PROVIDERS["groq"](settings(base_url=base_url)).llm.client._client
    assert str(sdk_client._prepare_url("/openai/v1/chat/completions")) == expected


# ================================================================== calls, for every provider

@pytest.fixture(params=sorted(PROVIDERS))
def reply(request):
    """reply(handler): one forced tool call through the real client, answered by `handler`."""
    name = request.param
    pytest.importorskip("langchain_" + name, reason="langchain-%s isn't installed" % name)

    def run(handler):
        client = PROVIDERS[name](settings(provider=name))
        sdk = getattr(client.sdk, SDK_CLIENT[name])(
            api_key="test-key", base_url="https://fake.test", max_retries=0,
            http_client=httpx.Client(transport=httpx.MockTransport(handler)))
        client.llm.client = sdk.chat.completions
        tools = list(data_tools().values()) + [decline_tool()]
        return LangChainModel(client).reply([HumanMessage("hi")], tools, "any")
    return run


def test_sends_tools_and_forces_a_call_then_parses_it(reply):
    sent = {}

    def handler(request):
        sent.update(json.loads(request.content))
        return httpx.Response(200, json={
            "id": "1", "object": "chat.completion", "created": 1, "model": "test-model",
            "choices": [{"index": 0, "finish_reason": "tool_calls", "message": {
                "role": "assistant", "content": None, "tool_calls": [
                    {"id": "c1", "type": "function", "function": {"name": "get_share", "arguments": "{\"city\": \"Pune\"}"}}]}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})

    out = reply(handler)
    assert out.tool_calls[0]["name"] == "get_share" and out.tool_calls[0]["args"] == {"city": "Pune"}
    assert sent["tool_choice"] == "required" and sent["model"] == "test-model"
    assert {t["function"]["name"] for t in sent["tools"]} == set(data_tools()) | {"cannot_answer"}


@pytest.mark.parametrize("status, body, error", [
    (401, {}, E.NotConfigured), (403, {}, E.NotConfigured), (404, {}, E.NotConfigured),
    (429, {}, E.ModelBusy), (500, {}, E.ModelUnavailable), (422, {}, E.AskError),
    (400, {"error": {"code": "tool_use_failed"}}, E.BadToolCall), (400, {"error": {"code": "other"}}, E.AskError),
])
def test_http_errors_become_our_errors(reply, status, body, error):
    with pytest.raises(error) as caught:
        reply(lambda request: httpx.Response(status, json=body, headers={"retry-after": "3"}))
    assert caught.type is error
    if error is E.ModelBusy:
        assert caught.value.retry_after == 3


@pytest.mark.parametrize("header, seconds", [("2.5125", 3), ("0", 0), ("-1", None), ("soon", None), ("inf", None), ("nan", None)])
def test_retry_after_is_rounded_up_or_ignored(reply, header, seconds):
    with pytest.raises(E.ModelBusy) as caught:
        reply(lambda request: httpx.Response(429, json={}, headers={"retry-after": header}))
    assert caught.value.retry_after == seconds


def test_the_sdk_does_not_retry_behind_our_back():
    assert PROVIDERS["groq"](settings()).llm.max_retries == 0


@pytest.mark.parametrize("failure, error", [(httpx.ReadTimeout, E.ModelTimeout), (httpx.ConnectError, E.ModelUnavailable)])
def test_network_failures(reply, failure, error):
    def handler(request):
        raise failure("failed", request=request)
    with pytest.raises(error) as caught:
        reply(handler)
    assert caught.type is error
