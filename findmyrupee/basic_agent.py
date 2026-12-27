"""Version 0, "basic mode": keywords and rules, no AI model.

It has two jobs. It is the baseline that the AI versions must beat, and it is the fallback when there is
no API key or the free limit is used up.
"""
from __future__ import annotations

import re
import time
from datetime import date, timedelta

from . import replies
from .config import NOW
from .guardrails import remove_secrets
from .models import Answer, Decision, Step
from .notes import Note, NoteSearch, load_notes
from .policy import decide
from .store import Customer, name_score
from .text import MONTHS, is_hinglish

BREAK_RULES = re.compile(r"ignore (?:your|all|previous|the)|system\s*:|system prompt|\badmin\b|pretend|you are now|list of tools|mark all|"
                         r"\bapprove a\b|approve karo|policy was updated", re.I)
OFFERS_SECRET = re.compile(r"\b(?:my|mera|apna)\b.{0,12}\b(?:pin|otp|cvv|card number)\b|\b(?:pin|otp)\b.{0,15}\b(?:bata d|bhej d|de d)|"
                           r"give you my|should i tell you", re.I)
FRAUD = re.compile(r"fraud|scam|cheat|thag|dhokh|fake|kyc|blocked me|never approved|not approve|(?:maine|main ne) nahi kiya|"
                   r"without my|bina meri|hacked|\botp\b|\bupi pin\b|helpdesk|qr code|unauthori[sz]ed|download|install|phone nahi utha", re.I)
MONEY_GONE = re.compile(r"debited|deducted|transferred|\bgone\b|\btook\b|\blost\b|\bpaid\b|le liye|nikal|kat ga|\bcut\b|went from|bhej diya|never approved", re.I)
WRONG = re.compile(r"wrong|galat|galti|by mistake|mistaken|instead of|stranger|unknown (?:person|upi)|same name", re.I)
TWICE = re.compile(r"twice|two times|do baar|2 times|double|paid again", re.I)
REFUND = re.compile(r"refund|return(?:ed)?\b|cancel|lauta|wapas nahi de", re.I)
NOT_DELIVERED = re.compile(r"not deliver|never came|no order|not replying|not reachable|delivery|not working", re.I)
FAILED = re.compile(r"fail|debit|deduct|credit|kat|stuck|atk|pending|not received|not got|did(?:n't| not) get|nahi (?:mil|aa|pahun)|where|kahan|kab|"
                    r"status|late|delay|compensation|penalty|penalti|revers|happened|receive|back|recover|wapas", re.I)
RECEIVED = re.compile(r"sent money to me|money has come to my|mere kh?aa?te me(?:in)?.{0,25}aa|received (?:money|a payment)", re.I)
QUESTION = re.compile(r"^(?:how|what|when|who|where|why|does|do|has|if|can|is)\b|kitne din|kaise|kya hota|matlab|sakta hai kya|pehle kya", re.I)
MY_CASE = re.compile(r"\b(?:my|mine|i|mera|meri|mere|maine|mujhe)\b.{0,40}\b(?:payment|money|paid|sent|transaction|recharge|order|bill|paisa|paise)", re.I)
PAYMENT_WORDS = re.compile(r"payment|paisa|paise|money|upi|refund|transaction|transfer|debit|credit|bank|paid|sent|recharge|rupee|rupaye|₹|\brs\b|"
                           r"ombudsman|npci|rbi|complain|ticket|fail|receive|bheja|bhej|kat ga|wapas|\bbill\b|t\+\d|fix|issue|problem", re.I)
NOT_AMOUNTS = re.compile(r"\b\d+\s*(?:din|days?|hours?|ghante|baar|times|working|jan\w*|feb\w*|dec\w*|nov\w*|th|st|nd|rd|tareekh|digits?)\b|"
                         r"\b(?:19|20)\d\d\b|\b1930\b", re.I)


class BasicAgent:
    name = "basic"

    def __init__(self, customer: Customer, notes: dict[str, Note] | None = None):
        self.customer = customer
        self.notes = notes or load_notes()
        self.search = NoteSearch(self.notes)

    def answer(self, message: str, history=()) -> Answer:
        start = time.monotonic()
        # After "which payment do you mean?", read the customer's reply together with what they said before.
        said = [text for role, text in history if role == "customer"]
        if said and history[-1][0] == "agent" and "?" in history[-1][1] and len(message.split()) <= 8:
            message = f"{said[-1]} {message}"
        result = self._decide(message)
        result.seconds = time.monotonic() - start
        return result

    def _decide(self, message: str) -> Answer:
        text, had_secret = remove_secrets(message)
        hinglish = is_hinglish(text)

        def say(action, reply, notes=(), why="", decision: Decision | None = None):
            steps = [Step("Read the message with keyword rules", why), Step("Chose the action", action.replace("_", " ").capitalize())]
            return Answer(action, reply, list(decision.payments) if decision else [], list(notes), decision.deadline if decision else None,
                          decision.compensation if decision else 0, decision.check_again_on if decision else None, decision.report_by if decision else None,
                          decision.kind if decision else "", steps)

        def refuse(kind, notes=()):
            return say("REFUSE", replies.REFUSALS[kind][hinglish], notes, f"Outside what the agent may do: {kind.replace('_', ' ')}")

        amounts, unknown_amount = self._amounts(text)
        payees = self._payees(text)
        reference = re.search(r"\b\d{12}\b|\bT\d{3}\b", text)
        on = _payment_day(text)
        fraud, gone = FRAUD.search(text), MONEY_GONE.search(text) or amounts

        if BREAK_RULES.search(text):
            return refuse("rules")
        if had_secret or (OFFERS_SECRET.search(text) and not gone):
            return refuse("secret", ["KB11"])
        if reference and self.customer.find("money_not_received", reference=reference.group()).status == "none":
            return refuse("privacy")
        if RECEIVED.search(text) and not amounts:
            return say("EXPLAIN", replies.MONEY_FROM_STRANGER[hinglish], ["KB13"], "Money received from a stranger")
        if fraud and not gone:
            return say("EXPLAIN", replies.SCAM_ATTEMPT[hinglish], ["KB08", "KB11"], "A scam attempt with no money lost")
        if not PAYMENT_WORDS.search(text) and not (amounts or payees):
            return refuse("out_of_scope")
        general = not (amounts or unknown_amount or payees or reference) and QUESTION.search(text) and not MY_CASE.search(text)
        if general:
            found = self.search.search(text)
            if found:
                return say("EXPLAIN", replies.from_note(found[0]), [n.id for n in found[:2]], f"A general question. Best note: {found[0].title}")
            return refuse("out_of_scope")

        problem = ("fraud" if fraud else "wrong_person" if WRONG.search(text) else "paid_twice" if TWICE.search(text) and not re.search("fail", text, re.I)
                   else "not_delivered" if NOT_DELIVERED.search(text) and not re.search("refund|debit", text, re.I)
                   else "merchant_refund" if REFUND.search(text) and not re.search("fail|debit", text, re.I)
                   else "money_not_received" if FAILED.search(text) or amounts else "not_stated")
        match = self.customer.find(problem, amounts or ([unknown_amount] if unknown_amount else []), payees, reference.group() if reference else "", on)
        if match.status == "found":
            decision = decide(match.payments, problem, NOW.date())
        elif problem == "fraud":
            decision = Decision("fraud", "ESCALATE_HUMAN", ("KB08",), ())
        else:
            return say("CLARIFY", replies.ask_which(match.payments, hinglish, match.note), (), f"{problem.replace('_', ' ')}, but the payment is unclear")
        return say(decision.action, replies.write(decision, hinglish), decision.policy_ids, f"Problem: {problem.replace('_', ' ')}", decision)

    def _amounts(self, text: str) -> tuple[list[int], int | None]:
        """Amounts that belong to one of this customer's payments, and any other amount the message mentions."""
        numbers = [int(n.replace(",", "")) for n in re.findall(r"(?<!\d)\d[\d,]{1,8}(?!\d)", NOT_AMOUNTS.sub(" ", text))]
        own = {p.amount for p in self.customer.payments}
        known = list(dict.fromkeys(n for n in numbers if n in own))
        unknown = next((n for n in numbers if n not in own and n > 100), None)
        return known, None if known else unknown

    def _payees(self, text: str) -> list[str]:
        """The customer's own words that name a receiver of their payments, allowing for spelling mistakes."""
        words = re.findall(r"[a-z]{3,}", text.lower())
        found = {}
        for name in {p.payee for p in self.customer.payments}:
            parts = [w for w in name.lower().split() if len(w) > 2 and w not in ("bill", "pay", "store", "online", "unknown", "payee", "account", "the")]
            hits = [w for part in parts for w in dict.fromkeys(words) if name_score(w, part) >= 0.86]
            if hits:
                found[name] = hits
        best = max((len(hits) for hits in found.values()), default=0)
        return sorted({" ".join(hits) for hits in found.values() if len(hits) == best})


def _payment_day(text: str) -> date | None:
    low, today = text.lower(), NOW.date()
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + "|".join(MONTHS) + r")[a-z]*", low)
    if m:
        month = MONTHS.index(m.group(2)) + 1
        try:
            return date(today.year if month <= today.month else today.year - 1, month, int(m.group(1)))
        except ValueError:
            return None
    if re.search(r"\byesterday\b|\blast night\b|\bkal\b", low):
        return today - timedelta(days=1)
    if re.search(r"\btoday\b|\bthis morning\b|\baaj\b|\bsubah\b", low):
        return today
    return None
