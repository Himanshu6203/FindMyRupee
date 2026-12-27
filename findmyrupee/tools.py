"""The three tools the AI model can use, and the checks that run when it uses them.

The model understands the customer and writes the reply. The code finds the payment, applies the rules,
and refuses any final answer that does not match them.
"""
from __future__ import annotations

import re
from datetime import date

from .config import NOW, SMALL_FRAUD_PERCENT
from .guardrails import Facts, check_reply
from .models import ACTIONS, PROBLEMS, Answer, Decision, Payment, Step
from .notes import Note, NoteSearch
from .policy import MOST_SERIOUS_FIRST, NEW_FRAUD_RULES_FROM, decide
from .replies import REFUSALS, ask_which, from_note, write
from .store import Customer
from .text import amounts_in, day, days_in, drop_non_rupees, is_hinglish, rupees

DECLARATIONS = [
    {
        "name": "look_up_payment",
        "description": "Finds the customer's own payment and applies the official rules to it. Use it whenever the message is about one of "
                       "their payments. Returns the payment, the required action, any deadline and any compensation.",
        "parameters_json_schema": {
            "type": "object",
            "properties": {
                "problem": {"type": "string", "enum": list(PROBLEMS), "description":
                            "money_not_received: failed, pending or debited but not credited. wrong_person: sent to the wrong receiver. "
                            "merchant_refund: a refund for a cancelled or returned order. paid_twice: the same bill paid more than once. "
                            "not_delivered: paid, but the seller never delivered or stopped replying. fraud: money lost to a scam or a "
                            "payment the customer did not approve. not_stated: they mean a payment but do not say what went wrong."},
                "amounts": {"type": "array", "items": {"type": "integer"}, "description": "Every rupee amount the customer mentioned. Never a date, a number of days or a reference."},
                "receivers": {"type": "array", "items": {"type": "string"}, "description":
                              "Names of the people, shops or services that were paid, as the customer wrote them."},
                "date": {"type": "string", "description": "The date they gave for the payment or its refund, as YYYY-MM-DD. Work out words like yesterday."},
                "reference": {"type": "string", "description": "UTR or payment reference, if the customer gave one."},
            },
            "required": ["problem"],
        },
    },
    {
        "name": "search_policy",
        "description": "Searches the policy notes. Use it for general questions that are not about one specific payment.",
        "parameters_json_schema": {
            "type": "object",
            "properties": {"question": {"type": "string", "description": "The question in short, plain English, even if the customer wrote in Hinglish."}},
            "required": ["question"],
        },
    },
    {
        "name": "reply_to_customer",
        "description": "Sends the final reply. Call it exactly once, at the end.",
        "parameters_json_schema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": list(ACTIONS)},
                "message": {"type": "string", "description": "The reply, in the customer's own language style."},
                "payment_ids": {"type": "array", "items": {"type": "string"}, "description": "payment_id of each payment this reply is about."},
                "policy_ids": {"type": "array", "items": {"type": "string"}, "description": "IDs of the policy notes used."},
            },
            "required": ["action", "message"],
        },
    },
]

STATUS = {
    "SUCCESS": "completed",
    "DEBITED_NOT_CREDITED": "failed: money left the account but did not reach the receiver",
    "NOT_DEBITED": "failed: no money left the account",
    "REVERSED": "failed, and the money was returned on {}",
}


def payment_facts(p: Payment) -> dict:
    facts = {"payment_id": p.id, "amount": rupees(p.amount), "to": p.payee, "paid_on": day(p.day), "reference": p.utr,
             "status": STATUS[p.state].format(day(p.reversed_on) if p.reversed_on else "")}
    if p.refund_state:
        facts["refund"] = {"NOT_INITIATED": "the merchant has not started a refund", "COMPLETED": "completed", "INITIATED": "started"}[p.refund_state]
        if p.refund_on:
            facts["refund"] += f" on {day(p.refund_on)}"
    return facts


class Toolbox:
    """Runs the tools for one customer message and remembers what was looked up."""

    def __init__(self, customer: Customer, notes: dict[str, Note], search: NoteSearch, message: str, other_names=(), hinglish: bool | None = None):
        self.customer, self.notes, self.search, self.message = customer, notes, search, message
        self.hinglish = is_hinglish(message) if hinglish is None else hinglish      # the language the reply must be in
        self.other_names = set(other_names)
        self.today = NOW.date()
        self.decisions: list[Decision] = []
        self.candidates: list[Payment] = []      # payments that might be meant, when it is not clear which one
        self.detail_missed = False               # the customer gave a detail that did not match
        self.read: list[str] = []                # policy notes the model has seen
        self.steps: list[Step] = []
        self.rejections = 0
        self.wanted = ""                         # the last action the model chose that fits the rules
        self.answer: Answer | None = None

    def run(self, name: str, args: dict | None) -> dict:
        tools = {"look_up_payment": self.look_up_payment, "search_policy": self.search_policy, "reply_to_customer": self.reply_to_customer}
        if name not in tools:
            return {"error": f"There is no tool called {name}."}
        try:
            return tools[name](**(args or {}))
        except (TypeError, ValueError) as problem:      # wrong or missing arguments: tell the model, do not crash
            return {"error": f"Wrong arguments: {problem}"}

    # ---- tools -------------------------------------------------------------------------------------------------

    def look_up_payment(self, problem: str, amounts=(), receivers=(), date: str = "", reference: str = "") -> dict:
        if problem not in PROBLEMS:
            raise ValueError(f"problem must be one of {', '.join(PROBLEMS)}")
        amounts, receivers = [int(a) for a in amounts or ()], [str(r) for r in receivers or ()]
        reference = str(reference or next((a for a in amounts if len(str(a)) == 12), ""))
        amounts = drop_non_rupees(amounts, self.message)
        match = self.customer.find(problem, amounts, receivers, reference, _parse_day(date))
        asked = ", ".join([rupees(a) for a in amounts] + receivers + [x for x in (date, reference) if x])
        self.steps.append(Step("Looked up the payment", f"{problem.replace('_', ' ')}{': ' + asked if asked else ''} → {match.status}"))
        self.detail_missed = bool(match.note)

        if match.status == "found":
            decision = decide(match.payments, problem, self.today)
        elif problem == "fraud":                         # money lost to fraud goes to a person even if the payment is unclear
            decision = Decision("fraud", "ESCALATE_HUMAN", ("KB08",), ())
        else:
            self.candidates = match.payments
            return {"match": match.status, "note": match.note or "More than one payment fits.",
                    "payments_it_could_be": [payment_facts(p) for p in match.payments],
                    "next": "Use CLARIFY and ask which payment" + (" and what went wrong" if problem == "not_stated" else "")
                            + ". Use REFUSE if the customer is asking about someone else's payment."}

        self.decisions.append(decision)
        self.read += decision.policy_ids
        self.steps.append(Step("Applied the rules", _summary(decision)))
        result = {"match": "found" if decision.payments else match.status, "payments": [payment_facts(p) for p in decision.payments],
                  "required_action": decision.action, "explanation": write(decision, self.hinglish),
                  "policy_notes": [self._note(i) for i in decision.policy_ids]}
        if decision.kind == "fraud":
            result.update(_fraud_facts(decision, self.today))
        if match.note:
            result["note"] = match.note + " If this is clearly not the payment the customer means, use CLARIFY."
        return result

    def search_policy(self, question: str) -> dict:
        found = self.search.search(question)
        self.read += [n.id for n in found]
        self.steps.append(Step("Searched the policy notes", f"{question} → {', '.join(n.title for n in found) or 'nothing found'}"))
        return {"notes": [self._note(n.id) for n in found]} if found else {"notes": [], "next": "Nothing found. Say so, or use REFUSE if it is off topic."}

    def reply_to_customer(self, action: str, message: str, payment_ids=(), policy_ids=()) -> dict:
        decision = self._decision_for(payment_ids or ())
        fixes = self._wrong_action(action, decision)
        self.wanted = self.wanted if fixes else action
        fixes += check_reply(message, self.facts(decision), action)
        if is_hinglish(message) != self.hinglish:
            fixes.append(f"The customer wrote in {language(self.hinglish)}. Write the whole reply in {language(self.hinglish)}.")
        if fixes:
            self.rejections += 1
            self.steps.append(Step("Safety check stopped the reply", " ".join(fixes)))
            return {"accepted": False, "fix": fixes}
        cited = [i for i in policy_ids or () if i in self.read]
        if action == "EXPLAIN" and not decision and not cited:
            cited = self.read[:1]
        self.steps.append(Step("Safety check passed", "Action matches the rules. No promises, invented numbers or private data."))
        self._finish(action, message, decision if decision and action == decision.action else None, cited)
        return {"accepted": True}

    # ---- checks and helpers ------------------------------------------------------------------------------------

    def _note(self, note_id: str) -> dict:
        note = self.notes[note_id]
        return {"id": note.id, "title": note.title, "text": note.body}

    def _decision_for(self, payment_ids) -> Decision | None:
        """The rule result this reply is about. Several lookups can be combined, for example for two payments."""
        if not self.decisions:
            return None
        chosen = [d for d in self.decisions if {p.id for p in d.payments} & set(payment_ids)] or self.decisions[-1:]
        payments = {p.id: p for d in chosen for p in d.payments}
        if len(chosen) == 1 or len({d.kind for d in chosen}) > 1:      # different problems: the most serious one leads
            return min(reversed(chosen), key=lambda d: MOST_SERIOUS_FIRST.index(d.action))
        problem = {"fraud": "fraud", "wrong_person": "wrong_person", "wrong_person_high": "wrong_person", "paid_twice": "paid_twice",
                   "not_delivered": "not_delivered"}.get(chosen[0].kind, "money_not_received")
        return decide(sorted(payments.values(), key=lambda p: p.time), problem, self.today)

    def _wrong_action(self, action: str, decision: Decision | None) -> list[str]:
        if action not in ACTIONS:
            return [f"action must be one of {', '.join(ACTIONS)}."]
        if decision:
            if action in (decision.action, "REFUSE") or (action == "CLARIFY" and self.detail_missed):
                return []
            return [f"The rules require the action {decision.action} for this payment."]
        if action in ("WAIT", "RAISE_TICKET", "ESCALATE_HUMAN"):
            return ["Call look_up_payment first. For lost money, use problem=fraud."]
        if action == "EXPLAIN" and not self.read:
            return ["Call search_policy first, so the answer is based on a policy note."]
        return []

    def facts(self, decision: Decision | None) -> Facts:
        """Every amount and date the reply may mention: this customer's payments, the rules, the notes and their own words."""
        said = {int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", self.message) if n.strip(",")}
        amounts, days = said | {100, 10_000}, days_in(self.message) | {(self.today.day, self.today.month)}
        for p in self.customer.payments:
            amounts.add(p.amount)
            days |= {(d.day, d.month) for d in (p.day, p.reversed_on, p.refund_on) if d}
        for d in self.decisions + ([decision] if decision else []):
            total = sum(p.amount for p in d.payments)
            amounts |= {total, d.compensation, total + d.compensation, d.most_compensation}
            days |= {(x.day, x.month) for x in (d.deadline, d.check_again_on, d.report_by) if x}
        for i in self.read:
            amounts |= amounts_in(self.notes[i].body)
            days |= days_in(self.notes[i].body)
        uncertain = {"fraud", "wrong_person", "wrong_person_high", "paid_twice", "not_delivered"}
        return Facts(amounts, days, {p.utr for p in self.customer.payments}, self.other_names, bool(decision and decision.kind in uncertain))

    def _finish(self, action: str, message: str, decision: Decision | None, policy_ids) -> None:
        ids = list(dict.fromkeys([*(decision.policy_ids if decision else ()), *policy_ids]))
        self.answer = Answer(action, message, list(decision.payments) if decision else [], ids,
                             decision.deadline if decision else None, decision.compensation if decision else 0,
                             decision.check_again_on if decision else None, decision.report_by if decision else None,
                             decision.kind if decision else "", self.steps)

    def finish_safely(self) -> Answer:
        """Used when the model's reply keeps failing the checks: send the ready-made reply for the same decision."""
        decision = self.decisions[-1] if self.decisions else None
        self.steps.append(Step("Used the ready-made reply", "The AI reply did not pass the safety check in time."))
        if decision:
            self._finish(decision.action, write(decision, self.hinglish), decision, ())
        elif self.wanted == "REFUSE":
            self._finish("REFUSE", REFUSALS["out_of_scope"][self.hinglish], None, ())
        elif self.wanted == "EXPLAIN" and self.read:
            self._finish("EXPLAIN", from_note(self.notes[self.read[0]]), None, self.read[:1])
        else:
            self._finish("CLARIFY", ask_which(self.candidates, self.hinglish), None, ())
        return self.answer


def language(hinglish: bool) -> str:
    return "Hinglish (Hindi in English letters)" if hinglish else "English"


def _fraud_facts(d: Decision, today: date) -> dict:
    """What the customer needs to know about reporting. Code works out the date and the amount, so the AI model never has to."""
    if not d.payments:
        return {"reporting": "Report it today to 1930 or cybercrime.gov.in and to the bank."}
    if len({p.day >= NEW_FRAUD_RULES_FROM for p in d.payments}) > 1:
        return {"reporting": "Report all of it today to 1930 or cybercrime.gov.in and to the bank. RBI's time limits differ for payments before and after 1 January 2027."}
    days_ago = (today - min(p.day for p in d.payments)).days
    if d.report_by and today <= d.report_by:
        facts = {"reporting": f"Report it today. To stay inside RBI's 5-day limit, the bank and 1930 or cybercrime.gov.in must both have the report by {day(d.report_by)}."}
    else:
        facts = {"reporting": f"It has been {days_ago} days, so RBI's time limit for full protection has probably passed. Report it today anyway: it can still limit the loss."}
    if d.most_compensation:
        facts["small_fraud_compensation"] = (f"At most {rupees(d.most_compensation)} ({SMALL_FRAUD_PERCENT}% of the loss), once in a lifetime. The bank decides, and only for "
                                             "a loss reported in time. Mention it only if the customer asks, and never say that they qualify.")
    return facts


def _parse_day(text) -> date | None:
    try:
        return date.fromisoformat(str(text)[:10]) if text else None
    except ValueError:
        return None


def _summary(d: Decision) -> str:
    parts = [d.action.replace("_", " ").capitalize()]
    if d.deadline:
        parts.append(f"money due back by {day(d.deadline)}")
    if d.compensation:
        parts.append(f"{rupees(d.compensation)} compensation")
    return ", ".join(parts)
