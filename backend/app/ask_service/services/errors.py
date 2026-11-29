"""Failures the controller turns into HTTP errors. Messages are safe to show to the user."""
import math


class AskError(Exception):
    status_code = 503
    message = "The assistant isn't available right now. The dashboard numbers are unaffected."

    def __init__(self, message: str = None, retry_after: int = None):
        self.message = message or self.message
        self.retry_after = retry_after
        super().__init__(self.message)


class NotConfigured(AskError):
    message = "The assistant isn't set up: check the LLM_ settings in backend/.env, then restart the API."


class NoData(AskError):
    message = "There's no crawled data yet: run the crawler and the checks first."


class ModelUnavailable(AskError):
    """A connection problem or 5xx: worth one retry."""


class ModelBusy(AskError):
    """The provider's usage limit. retry_after (seconds) is how long it asked us to wait, if it said."""
    message = "The AI model is over its usage limit. Try again in a minute."

    def __init__(self, retry_after: int = None):
        minutes = math.ceil((retry_after or 0) / 60)
        super().__init__("The AI model's usage limit is used up. Try again in about %d minutes." % minutes
                         if minutes > 1 else None, retry_after)


class ModelTimeout(AskError):
    status_code = 504
    message = "That took too long, so I stopped. Try a narrower question."


class TooManyQuestions(AskError):
    status_code = 429
    message = "Too many questions in a short time. Try again in a minute."


class BadToolCall(Exception):
    """The model produced a malformed tool call. The agent asks it to try again; never shown to the user."""
