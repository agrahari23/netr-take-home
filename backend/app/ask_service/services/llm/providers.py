"""Every provider we support. This is the only file that names a vendor.

To add one, write a function that returns a Client and add it to PROVIDERS. Imports are inside the functions,
so only the chosen provider's package has to be installed.
"""
from types import ModuleType
from typing import Callable, Dict, NamedTuple

from langchain_core.language_models import BaseChatModel

from app.config.ask import LLM_SDK_RETRIES, LLM_TIMEOUT_S
from app.config.llm import LLMSettings


class Client(NamedTuple):
    llm: BaseChatModel
    sdk: ModuleType     # where its exceptions live; the groq and openai packages use the same class names


# Addresses are always passed explicitly. Left empty, the SDKs fall back to their own variables
# (GROQ_BASE_URL, OPENAI_BASE_URL...), so a leftover one could send the key to the wrong server.

def _groq(s: LLMSettings) -> Client:
    import groq
    from langchain_groq import ChatGroq
    url = (s.base_url or "https://api.groq.com").rstrip("/")
    if url.endswith("/openai/v1"):      # the groq client adds this part itself
        url = url[:-len("/openai/v1")]
    return Client(ChatGroq(model=s.model, api_key=s.api_key, base_url=url, temperature=0,
                           timeout=LLM_TIMEOUT_S, max_retries=LLM_SDK_RETRIES), groq)


def _openai(s: LLMSettings) -> Client:
    """OpenAI, or any server with an OpenAI-compatible API (set LLM_BASE_URL). Needs langchain-openai."""
    import openai
    from langchain_openai import ChatOpenAI
    # No temperature: some OpenAI models reject it.
    return Client(ChatOpenAI(model=s.model, api_key=s.api_key, base_url=s.base_url or "https://api.openai.com/v1",
                             timeout=LLM_TIMEOUT_S, max_retries=LLM_SDK_RETRIES, use_responses_api=False), openai)


PROVIDERS: Dict[str, Callable[[LLMSettings], Client]] = {"groq": _groq, "openai": _openai}
