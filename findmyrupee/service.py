"""Puts the pieces together for the app and the evaluation: pick an agent, and fall back to basic mode if the AI is not available."""
from __future__ import annotations

from .ai_agents import OnePromptAgent, ToolAgent
from .basic_agent import BasicAgent
from .config import gemini_key
from .llm import AIUnavailable, DailyLimitReached, Gemini
from .models import ACTIONS, Answer
from .notes import load_notes
from .store import Store

LABELS = {"basic": "Basic mode (no AI)", "one_prompt": "AI, one prompt", "tools": "AI with tools"}


class Service:
    def __init__(self, llm: Gemini | None = None):
        self.store = Store()
        self.notes = load_notes()
        key = gemini_key()
        self.llm = llm or (Gemini(key) if key else None)

    def agent(self, kind: str, user_id: str):
        customer = self.store.customer(user_id)
        if kind == "basic":
            return BasicAgent(customer, self.notes)
        if not self.llm:
            raise AIUnavailable("No Gemini API key found. Add GEMINI_API_KEY to your .env file.")
        others = [c.name for c in self.store.customers.values() if c.id != user_id]
        return {"one_prompt": OnePromptAgent, "tools": ToolAgent}[kind](customer, self.llm, self.notes, others)

    def answer(self, kind: str, user_id: str, message: str, history=()) -> Answer:
        """Never leaves the customer without an answer: if the AI fails, basic mode replies and says so."""
        try:
            result = self.agent(kind, user_id).answer(message, history)
            if result.action in ACTIONS and result.reply:
                return result
            notice = "The AI gave an incomplete answer, so basic mode answered this one."
        except DailyLimitReached:
            notice = "The free AI limit for today is used up, so basic mode answered this one."
        except AIUnavailable as problem:
            notice = f"The AI is not available right now, so basic mode answered this one. ({problem})"
        result = self.agent("basic", user_id).answer(message, history)
        result.notice = notice
        return result
