"""Which AI model the ask-box uses. Read from the environment only; no provider is assumed in code.

    LLM_PROVIDER   a name in app/ask_service/services/llm/providers.py (groq, openai)
    LLM_MODEL      the provider's model id; it must support tool calling
    LLM_API_KEY    the provider's key
    LLM_API_KEY2   optional: backup key (same provider and model), used only when the first reaches its limit
    LLM_BASE_URL   optional: another server for the same provider's API. The keys are sent there.
"""
import os
from dataclasses import dataclass, field
from typing import List


@dataclass(frozen=True)
class LLMSettings:
    provider: str
    model: str
    api_key: str = field(repr=False)    # never printed, e.g. in a traceback or log line
    base_url: str = ""                  # empty = the provider's own address
    backup_api_key: str = field(default="", repr=False)

    def missing(self) -> List[str]:
        required = {"LLM_PROVIDER": self.provider, "LLM_MODEL": self.model, "LLM_API_KEY": self.api_key}
        return [name for name, value in required.items() if not value]


def llm_settings() -> LLMSettings:
    def env(name: str) -> str:
        return os.getenv(name, "").strip()
    return LLMSettings(env("LLM_PROVIDER").lower(), env("LLM_MODEL"), env("LLM_API_KEY"), env("LLM_BASE_URL"),
                       env("LLM_API_KEY2"))
