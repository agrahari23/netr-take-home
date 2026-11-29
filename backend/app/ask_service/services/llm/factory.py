"""Build the configured model, or say exactly which setting is wrong."""
from dataclasses import replace
from typing import Optional
from urllib.parse import urlparse

from app.ask_service.services.errors import NotConfigured
from app.ask_service.services.llm.base import ChatModel
from app.ask_service.services.llm.fallback import FallbackModel
from app.ask_service.services.llm.langchain_model import LangChainModel
from app.ask_service.services.llm.providers import PROVIDERS
from app.config.llm import LLMSettings, llm_settings

_FIX = " in backend/.env, then restart the API."


def build_model(settings: Optional[LLMSettings] = None) -> ChatModel:
    s = settings or llm_settings()
    if s.missing():
        raise NotConfigured("The assistant isn't set up: add " + ", ".join(s.missing()) + _FIX)
    if s.provider not in PROVIDERS:
        raise NotConfigured("LLM_PROVIDER isn't supported. Use one of: " + ", ".join(sorted(PROVIDERS)) + _FIX)
    if s.base_url:
        url = urlparse(s.base_url)
        if url.scheme not in ("http", "https") or not url.netloc:
            raise NotConfigured("LLM_BASE_URL must start with http:// or https://. Fix it" + _FIX)
    try:
        model = LangChainModel(PROVIDERS[s.provider](s))
        if not s.backup_api_key or s.backup_api_key == s.api_key:
            return model
        return FallbackModel([model, LangChainModel(PROVIDERS[s.provider](replace(s, api_key=s.backup_api_key)))])
    except ImportError:
        raise NotConfigured("The package for LLM_PROVIDER=%s isn't installed. Run: pip install langchain-%s"
                            % (s.provider, s.provider))
