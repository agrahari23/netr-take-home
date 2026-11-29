"""Declining is a tool call, so it's a deliberate choice, and the wording is ours, not the model's."""
from typing import Literal

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.metrics_service import services as S
from app.metrics_service.services.common import nice_day

DECLINE_TOOL = "cannot_answer"

_TEXT = {
    "units_in_stock": "The platform only shows whether a product is in or out of stock, not how many units are "
                      "left. I can tell you which products are out, where and since when.",
    "sales": "Sales, orders and revenue aren't in this data. It covers search visibility, price and whether "
             "products are in stock.",
    "ad_spend": "Ad spend and budgets aren't in this data. I can show how many first-screen slots each brand held "
                "as sponsored, but not what anyone paid.",
    "future": "I can't predict what happens next. I can show what has changed up to {last}.",
    "outside_dates": "The data only covers {first} to {last}. Ask about a day in that range.",
    "not_tracked": "That isn't something we track. Ask me which keywords, stores, cities and brands are covered.",
    "unclear": "I'm not sure what you'd like to look up. Try naming a keyword, city, store, brand or dates.",
    "greeting": "Hi! Ask me about {brand}'s search visibility, competitors or stock, from {first} to {last}.",
    "off_topic": "I can only help with {brand}'s search visibility, competitors and stock.",
}


# A live model declined a poem as 'greeting', and ad spend "last week" as 'outside_dates'.
_WHEN = (
    "Choose by WHAT is asked for, before when. units_in_stock, sales and ad_spend (what anyone spent, paid, bid or "
    "budgeted) come first, whatever dates are mentioned: we never have them for any date. off_topic: any request "
    "that isn't about this data, such as a poem, a joke, code or general knowledge. greeting: ONLY a greeting or "
    "thanks, with no request. future: predictions. outside_dates: ONLY if we do track what they asked for, but not "
    "for those dates. not_tracked: a keyword, store, city or brand we don't track. unclear: none of these fit.")


class DeclineArgs(BaseModel):
    reason: Literal["units_in_stock", "sales", "ad_spend", "future", "outside_dates", "not_tracked", "unclear",
                    "greeting", "off_topic"] = Field(description=_WHEN)


def decline_text(reason: str) -> str:
    days = S.meta().days
    return _TEXT[reason].format(brand=S.BRAND, first=nice_day(days[0]), last=nice_day(days[-1]))


def decline_tool() -> StructuredTool:
    return StructuredTool.from_function(decline_text, name=DECLINE_TOOL, args_schema=DeclineArgs, description=(
        "Use instead of guessing when the data can't answer: units left, sales, ad spend, predictions, dates or "
        "items we don't track, unclear or off-topic questions, greetings. If only PART of the question can't be "
        "answered, call this together with the data tools for the rest."))
