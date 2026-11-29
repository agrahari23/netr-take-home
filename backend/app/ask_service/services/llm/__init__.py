"""The AI model behind one small interface. The agent only knows ChatModel; providers.py knows the vendors."""
from app.ask_service.services.llm.base import ChatModel
from app.ask_service.services.llm.factory import build_model

__all__ = ["ChatModel", "build_model"]
