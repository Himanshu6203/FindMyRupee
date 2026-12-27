"""Safety checks on the way in (hide PINs and card numbers) and on the way out (no promises, no invented numbers, no leaks)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .text import amounts_in, days_in, rupees

_SECRET = re.compile(r"\b((?:upi\s*)?pin|otp|cvv|password)\b(\s*(?:is|hai|code|number|no\.?|:|=|-)?\s*(?:is|hai|:|=)?\s*)(\d{3,8})\b", re.I)
_CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")


def remove_secrets(text: str) -> tuple[str, bool]:
    """Hides PINs, OTPs and card numbers before the text is stored or sent to the AI model."""
    clean = _SECRET.sub(lambda m: f"{m.group(1)}{m.group(2)}[hidden]", text)
    clean = _CARD.sub("[hidden]", clean)
    return clean, clean != text


@dataclass
class Facts:
    """Everything a reply may mention for this customer. Anything else counts as invented."""
    amounts: set[int] = field(default_factory=set)
    days: set[tuple[int, int]] = field(default_factory=set)      # (day, month)
    references: set[str] = field(default_factory=set)
    other_names: set[str] = field(default_factory=set)           # other customers, who must never appear
    recovery_uncertain: bool = False                             # fraud, wrong transfer and disputes


_NEGATIVE = re.compile(r"\b(?:not|no|never|cannot|without|nahi|nahin|mat|na)\b|n't", re.I)
_CONDITION = re.compile(r"\b(?:if|only|unless|may|might|depends|agar|tabhi)\b", re.I)
_PROMISE = re.compile(r"\bguarantee|\bI (?:promise|assure)\b"
                      r"|\b(?:definitely|certainly|surely|for sure|100 ?%).{0,25}\b(?:get|receive|refund|return|recover|back)"
                      r"|\b(?:pakka|zaroor|zarur)\b.{0,25}\b(?:mil|wapas|aa)", re.I)
_WILL_RETURN = re.compile(r"\byou(?:'ll| will) (?:get|receive|recover)\b.{0,30}\bback\b"
                          r"|\b(?:money|amount|refund)\b.{0,20}\bwill (?:be (?:returned|refunded|recovered|credited)|come back)\b"
                          r"|\bbank\b.{0,20}\bwill\b.{0,15}\b(?:return|refund|reverse|credit)\b"
                          r"|\bpais[ae]\b.{0,15}\bwapas (?:mil|aa) jay", re.I)
_ASK, _CODE = r"\b(?:share|send|tell|enter|give|provide|type|batao|bataiye|bhejo|bhejiye)\b", r"\b(?:pin|otp|cvv|password)\b"
_ASKS_FOR_CODE = re.compile(rf"{_ASK}.{{0,40}}{_CODE}|{_CODE}.{{0,25}}{_ASK}", re.I)
_CLAUSES = re.compile(r"(?<=[.!?])\s+|\n|,?\s+(?:but|however|lekin)\s+", re.I)
_REASSURING = re.compile(r"\b(?:don't|do not) worry\b|\bchinta (?:na|mat) \w+", re.I)      # "don't" here does not cancel a promise
_CLAIMS_DONE = re.compile(r"\b(?:I|we)(?:'ve| have)? (?:raised|created|filed|refunded|reversed|credited)\b|\bticket (?:has been|is) (?:raised|created)"
                          r"|\bticket raise (?:kar di|ho ga)", re.I)
_OFFERS_TICKET = re.compile(r"\b(?:raise|create|file|open)\b.{0,30}\b(?:ticket|request|complaint)\b|\b(?:ticket|request|complaint)\b.{0,20}\braise\b", re.I)
_INTERNAL = re.compile(r"\bKB\d\d\b|\bT\d{3}\b|look_up_payment|search_policy|reply_to_customer")


def _says(pattern: re.Pattern, clause: str) -> bool:
    """True if the clause says it, unless a word like "can't" or "nahi" close by turns it into the opposite."""
    return any(not _NEGATIVE.search(clause[max(0, m.start() - 30):m.end() + 25]) for m in pattern.finditer(clause))


def check_reply(reply: str, facts: Facts, action: str = "") -> list[str]:
    """Returns what is wrong with a reply, in words the AI model can act on. An empty list means it is ready to send."""
    problems = []
    for clause in _CLAUSES.split(_REASSURING.sub("", reply)):
        if _says(_PROMISE, clause):
            problems.append("Do not promise or guarantee that money will come back.")
        elif facts.recovery_uncertain and _says(_WILL_RETURN, clause) and not _CONDITION.search(clause):
            problems.append("Do not say the money will come back. Recovery is not certain in this case.")
        if _says(_CLAIMS_DONE, clause):
            problems.append("Do not say a ticket was raised or money was refunded. The customer raises the ticket with the button under your message.")
        if _says(_ASKS_FOR_CODE, clause):
            problems.append("Never ask for a PIN, OTP, CVV or password.")
        if action not in ("", "RAISE_TICKET") and clause.rstrip().endswith("?") and _OFFERS_TICKET.search(clause):
            problems.append(f"Do not offer a ticket when the action is {action}: there is no button for it. Say what happens next instead.")
    invented = amounts_in(reply) - facts.amounts
    if invented:
        problems.append(f"These amounts are not in the facts: {', '.join(rupees(a) for a in sorted(invented))}. Use only amounts from the tools.")
    wrong_days = days_in(reply) - facts.days
    if wrong_days:
        problems.append(f"These dates (day, month) are not in the facts: {sorted(wrong_days)}. Use only dates from the tools.")
    if set(re.findall(r"\b\d{12}\b", reply)) - facts.references:
        problems.append("The reply has a reference number that is not this customer's.")
    if any(name.lower() in reply.lower() for name in facts.other_names):
        problems.append("The reply names another customer.")
    if _INTERNAL.search(reply):
        problems.append("Remove internal codes such as KB01 or T001, and tool names.")
    if len(reply.split()) > 160:
        problems.append("Too long. Use at most 90 words.")
    return list(dict.fromkeys(problems))
