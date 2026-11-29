"""One chat memory and one rate limiter per API process. Tests override these two functions."""
from app.ask_service.services import AskService, ChatMemory, QuestionLimiter, build_model

_service = AskService(build_model, ChatMemory())
_limiter = QuestionLimiter()


def get_service() -> AskService:
    return _service


def get_limiter() -> QuestionLimiter:
    return _limiter
