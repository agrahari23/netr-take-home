"""A stand-in for the AI model that replays fixed replies, so the agent can be tested without a key or network."""
from langchain_core.messages import AIMessage

from app.ask_service.services.llm import ChatModel


def calls(*pairs):
    return AIMessage(content="", tool_calls=[{"name": n, "args": a, "id": "c%d" % i} for i, (n, a) in enumerate(pairs)])


def say(text):
    return AIMessage(content=text)


class ScriptedModel(ChatModel):
    def __init__(self, *replies):
        self.replies = list(replies)
        self.seen = []          # (messages, tool_choice) for each model call

    def reply(self, messages, tools, tool_choice):
        self.seen.append((list(messages), tool_choice))
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
