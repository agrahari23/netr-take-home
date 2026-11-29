"""Adapts any provider's LangChain client to ChatModel, and its errors to ours."""
import logging
import math

from app.ask_service.services.errors import (AskError, BadToolCall, ModelBusy, ModelTimeout, ModelUnavailable,
                                             NotConfigured)
from app.ask_service.services.llm.base import ChatModel
from app.ask_service.services.llm.providers import Client

log = logging.getLogger("ask")


def _error_code(e):
    """The groq SDK gives {'error': {'code': ...}}; the openai SDK gives {'code': ...}."""
    body = e.body if isinstance(e.body, dict) else {}
    inner = body.get("error", body)
    return inner.get("code") if isinstance(inner, dict) else None


def _retry_after(e):
    """Seconds to wait, rounded up so we never retry early. None if missing or not a plain number."""
    try:
        seconds = float(e.response.headers.get("retry-after", ""))
        return math.ceil(seconds) if seconds >= 0 else None
    except (ValueError, OverflowError):
        return None


class LangChainModel(ChatModel):
    def __init__(self, client: Client):
        self._llm, self._sdk = client.llm, client.sdk

    def reply(self, messages, tools, tool_choice):
        sdk = self._sdk
        try:
            return self._llm.bind_tools(tools, tool_choice=tool_choice).invoke(messages)
        except sdk.RateLimitError as e:
            raise ModelBusy(_retry_after(e))
        except sdk.APITimeoutError:
            raise ModelTimeout()
        except (sdk.AuthenticationError, sdk.PermissionDeniedError):
            raise NotConfigured("The AI provider refused the request. Check that LLM_API_KEY in backend/.env is right "
                                "and can use LLM_MODEL, then restart the API.")
        except sdk.NotFoundError:
            raise NotConfigured("The AI provider couldn't find that model or address. Check LLM_MODEL and LLM_BASE_URL "
                                "in backend/.env, then restart the API.")
        except sdk.BadRequestError as e:
            if _error_code(e) == "tool_use_failed":
                raise BadToolCall()
            log.error("the model provider rejected the request: status=%s", e.status_code)
            raise AskError()
        except (sdk.APIConnectionError, sdk.InternalServerError) as e:
            log.warning("model call failed: %s", type(e).__name__)
            raise ModelUnavailable()
        except sdk.APIError as e:       # anything else. Details stay out of the reply.
            log.error("model call failed: %s", type(e).__name__)
            raise AskError()
