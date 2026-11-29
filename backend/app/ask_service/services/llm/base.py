"""What the agent needs from a model. Tests use their own version of this."""
from typing import List, Sequence

from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.tools import BaseTool


class ChatModel:
    """tool_choice: 'any' = must call a tool, 'auto' = may, 'none' = must answer."""

    def reply(self, messages: List[BaseMessage], tools: Sequence[BaseTool], tool_choice: str) -> AIMessage:
        raise NotImplementedError
