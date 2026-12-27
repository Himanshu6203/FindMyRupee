"""Builds the HTML pieces of the app: chat bubbles, the money trail, the passbook and the case file."""
from __future__ import annotations

from html import escape

from findmyrupee.config import NOW
from findmyrupee.models import Answer, Payment
from findmyrupee.policy import reversal_deadline
from findmyrupee.replies import nice_day
from findmyrupee.text import day, rupees
from findmyrupee.tools import payment_facts

DOTS = {"stuck": "var(--coin)", "good": "var(--good)", "bad": "var(--bad)", "plain": "var(--violet)"}
SOURCE_LABELS = {"official": "Official rule", "bank": "Bank guidance", "secondary": "Secondary source", "project_assumption": "Our own rule"}


def bubble(role: str, text: str) -> str:
    who = "You" if role == "customer" else "FindMyRupee"
    return f'<div class="fmr bubble {role}" aria-label="{who}">{escape(text)}</div>'


def where_is(p: Payment) -> tuple[int, str, str]:
    """Where one payment's money is: stop 0 (your account), 1 (between the banks) or 2 (the receiver), a tone, and a few words."""
    if p.state == "NOT_DEBITED":
        return 0, "good", "Never left your account"
    if p.state == "REVERSED":
        return 0, "good", f"Back since {nice_day(p.reversed_on)}"
    if p.state == "DEBITED_NOT_CREDITED":
        due = reversal_deadline(p)
        late = (NOW.date() - due).days
        return 1, "stuck", f"Between the banks, {late} day{'s' if late != 1 else ''} late" if late > 0 else f"Between the banks, due back by {nice_day(due)}"
    if p.refund_state == "INITIATED":
        return 1, "stuck", f"Refund on its way since {nice_day(p.refund_on)}"
    if p.refund_state == "COMPLETED":
        return 0, "good", f"Refunded on {nice_day(p.refund_on)}"
    if p.refund_state == "NOT_INITIATED":
        return 2, "stuck", "With the merchant, refund not started"
    return 2, "plain", "Received"


def headline(answer: Answer) -> str:
    """One line that answers "where is my money?"."""
    if not answer.payments:
        return {"CLARIFY": "Which payment is it?", "REFUSE": "It can't help with this one", "ESCALATE_HUMAN": "Fraud reported",
                "EXPLAIN": "A general question"}.get(answer.action, "Case file")
    p, n = answer.payments[0], len(answer.payments)
    money = rupees(sum(x.amount for x in answer.payments))
    if n > 1 and p.state == "SUCCESS" and answer.action == "RAISE_TICKET":
        return f"{rupees(p.amount)} went to {p.payee} {'twice' if n == 2 else f'{n} times'}"
    stop, _, _ = where_is(p)
    if p.state == "NOT_DEBITED":
        return f"{money} never left your account"
    if stop == 0:
        return f"{money} is back in your account"
    if stop == 1:
        if p.refund_state:
            return f"{money} is on its way back from {p.payee}"
        return f"{money} is {'still' if answer.action == 'WAIT' else 'stuck'} between the banks"
    return f"{money} is with {p.payee}"


def trail(answer: Answer, fresh: bool) -> str:
    """The signature drawing: three stops, with a coin at the one where the money is now.

    The solid line is the part the money has travelled. For a refund it runs from the shop back to the customer.
    """
    if not answer.payments:
        return ""
    p = answer.payments[0]
    stop, tone, _ = where_is(p)
    tone = "bad" if "KB08" in answer.policy_ids else tone
    refund = p.state == "SUCCESS" and p.refund_state in ("INITIATED", "COMPLETED") and tone != "bad"
    if refund:
        first, last = stop, 2                              # from the shop towards the customer
    else:
        first, last = 0, 1 if p.state == "REVERSED" else stop
    names = ["Your account", "On its way back" if refund else "Between the banks", p.payee]
    kinds = ["here" if i == stop else "" if first <= i <= last else "unused" for i in range(3)]
    stops = "".join(f'<div class="stop {kind}"><i></i>{escape(name)}</div>' for kind, name in zip(kinds, names, strict=True))
    came_from = (2 if refund else last if p.state == "REVERSED" else 0) - stop
    style = f"--start:{16.67 + 33.33 * first:.2f}%;--length:{33.33 * (last - first):.2f}%;--from:{came_from * 400}%"
    return (f'<div class="trail tone-{tone} {"fresh" if fresh else ""}" style="{style}" role="img" '
            f'aria-label="{escape(headline(answer))}">{stops}</div>')


def facts(answer: Answer) -> str:
    rows = []
    for p in answer.payments[:3]:
        rows.append(("Payment", f"{rupees(p.amount)} to {p.payee}, {day(p.day)}"))
    if answer.payments:
        rows.append(("Reference", ", ".join(p.utr for p in answer.payments[:3])))
    if answer.deadline:
        rows.append(("Money due back by", day(answer.deadline)))
    if answer.compensation:
        rows.append(("Compensation due", rupees(answer.compensation)))
    if answer.report_by and NOW.date() <= answer.report_by:
        rows.append(("Report the fraud by", day(answer.report_by)))
    return "<dl class='facts'>" + "".join(f"<dt>{escape(k)}</dt><dd>{escape(v)}</dd>" for k, v in rows) + "</dl>" if rows else ""


TICKET_REASONS = {
    "failed_overdue": "The bank’s time limit has passed. A ticket asks it to return the money and pay the compensation.",
    "reversed_late_unpaid": "The bank still owes the compensation. A ticket asks for it.",
    "wrong_person": "Your bank can ask the receiver’s bank for the money. The receiver has to agree.",
    "refund_overdue": "The refund was started but hasn’t arrived. A ticket asks for it to be traced.",
    "refund_not_started": "The seller has to start the refund. A ticket asks it to.",
    "paid_twice": "The seller has to confirm the extra payment. A ticket starts that.",
    "not_delivered": "The seller has to respond. A ticket starts a dispute.",
}


def next_step(answer: Answer) -> str:
    text = {
        "WAIT": (f"Wait until {day(answer.deadline)}. The bank has to act, not you." if answer.deadline
                 else f"Wait until {day(answer.check_again_on)}. If the refund hasn’t come by then, a ticket can be raised." if answer.check_again_on
                 else "Wait a few more days for the refund."),
        "RAISE_TICKET": TICKET_REASONS.get(answer.kind, "The bank or the seller has to act. A ticket asks them to."),
        "ESCALATE_HUMAN": "Passed to a person on the support team, with the note below.",
        "CLARIFY": "One more detail is needed before anything can be checked.",
        "REFUSE": "It only works on UPI payment problems, and only on your own payments.",
        "EXPLAIN": "Nothing more to do." if answer.payments else "Answered from the policy notes.",
    }[answer.action]
    return f'<div class="next"><h3>What happens next</h3><p>{escape(text)}</p></div>'


def rules(answer: Answer, notes: dict) -> str:
    items = []
    for note_id in answer.policy_ids:
        note = notes.get(note_id)
        if note and not note.internal:
            title = escape(note.title)
            linked = f'<a href="{escape(note.source_url)}" target="_blank" rel="noopener">{title}</a>' if note.source_url else title
            items.append(f'<li><span>{linked}</span><span class="quiet">{SOURCE_LABELS.get(note.source_type, "")}</span></li>')
    return f'<div class="next"><h3>Rules used</h3><ul class="rules">{"".join(items)}</ul></div>' if items else ""


def how_it_decided(answer: Answer, rupee_cost: float | None) -> str:
    steps = "".join(f"<li>{escape(s.title)}<span>{escape(s.detail)}</span></li>" for s in answer.steps)
    if answer.ai_calls:
        extra = f"{answer.seconds:.1f} seconds, {answer.ai_calls} AI request{'s' if answer.ai_calls > 1 else ''}"
        extra += "." if rupee_cost is None else f", about ₹{rupee_cost:.2f} at paid prices."
    else:
        extra = "Answered by keyword rules, without AI."
    return f'<div class="fmr"><ol class="steps">{steps}</ol><p class="quiet">{extra}</p></div>'


def team_note(answer: Answer, customer, message: str) -> str:
    """What a support person sees, so the customer never has to explain it again."""
    lines = [f"Customer: {customer.name}", f"They said: “{message}”"]
    for p in answer.payments:
        f = payment_facts(p)
        lines.append(f"Payment: {f['amount']} to {f['to']}, {f['paid_on']}, reference {f['reference']}")
        lines.append(f"Status: {f['status']}" + (f". Refund: {f['refund']}" if "refund" in f else ""))
    if answer.deadline:
        lines.append(f"Money due back by {day(answer.deadline)}. Compensation due so far: {rupees(answer.compensation)}")
    return "\n".join(lines)


def passbook(customer) -> str:
    rows = []
    for p in customer.payments:
        stop, tone, words = where_is(p)
        spot = ["0", "18px", "36px"][stop]
        rows.append(f'<tr><td class="date">{p.day.day} {p.day:%b}{"" if p.day.year == NOW.year else f" {p.day.year}"}</td><td>{escape(p.payee)}<div class="quiet status">'
                    f'<span class="mini" style="--spot:{spot};--dot:{DOTS[tone]}"></span><span>{escape(words)}</span></div></td>'
                    f'<td class="amount">{rupees(p.amount)}</td></tr>')
    first = escape(customer.name.split()[0])
    return (f'<div class="fmr passbook"><h3>{first}’s payments</h3><table><thead><tr><th>Date</th><th>Paid to, and where the money is</th>'
            f'<th class="amount">Amount</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
