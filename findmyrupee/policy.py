"""The rule engine. Plain code decides dates, compensation and the next action, so the AI model never has to.

Each rule points to a note in knowledge_base/ (KB01, KB02, ...) that says where it comes from.
"""
from __future__ import annotations

from datetime import date, timedelta

from .config import COMPENSATION_PER_DAY, FRAUD_REPORT_DAYS, HIGH_VALUE, REFUND_WAIT_DAYS, REVERSAL_DAYS, SMALL_FRAUD_CAP, SMALL_FRAUD_MAX_LOSS, SMALL_FRAUD_PERCENT
from .models import Decision, Payment

NEW_FRAUD_RULES_FROM = date(2027, 1, 1)
MOST_SERIOUS_FIRST = ("ESCALATE_HUMAN", "RAISE_TICKET", "WAIT", "EXPLAIN")


def reversal_deadline(p: Payment) -> date:
    """A failed payment must come back by T+1 (to a person) or T+5 (to a merchant), in calendar days."""
    return p.day + timedelta(days=REVERSAL_DAYS[p.kind])


def decide(payments: list[Payment], problem: str, today: date) -> Decision:
    """Applies the rules to one payment, or to a group that belongs together, and combines the results."""
    results = [_decide_one(p, problem, today) for p in payments]
    main = min(results, key=lambda d: MOST_SERIOUS_FIRST.index(d.action))
    return Decision(kind=main.kind, action=main.action, policy_ids=main.policy_ids, payments=tuple(payments),
                    deadline=main.deadline, days_late=main.days_late, check_again_on=main.check_again_on,
                    compensation=sum(d.compensation for d in results), **(_fraud_limits(payments) if main.kind == "fraud" else {}))


def _fraud_limits(payments: list[Payment]) -> dict:
    """The last safe day to report a fraud, and the most RBI's small-fraud compensation could be.

    RBI counts five calendar days from the payment, but does not say whether the payment day itself counts. We count it,
    because the earlier date is the safe one. Payments before 2027 use working days, so there is no date to give.
    """
    if any(p.day < NEW_FRAUD_RULES_FROM for p in payments):
        return {}
    loss = sum(p.amount for p in payments)
    most = min(loss * SMALL_FRAUD_PERCENT // 100, SMALL_FRAUD_CAP) if loss <= SMALL_FRAUD_MAX_LOSS else 0
    return dict(report_by=min(p.day for p in payments) + timedelta(days=FRAUD_REPORT_DAYS - 1), most_compensation=most)


def _decide_one(p: Payment, problem: str, today: date) -> Decision:
    def result(kind, action, *notes, **extra):
        return Decision(kind, action, notes, (p,), **extra)

    if problem == "fraud":
        return result("fraud", "ESCALATE_HUMAN", "KB08", "KB10" if p.day >= NEW_FRAUD_RULES_FROM else "KB09")

    # The payment's real status comes first. "Sent to the wrong person" can turn out to be a failed payment.
    if p.state != "SUCCESS":
        return _failed(p, today, result)
    if p.refund_state:
        return _refund(p, today, result)
    if problem == "wrong_person":
        if p.amount > HIGH_VALUE:
            return result("wrong_person_high", "ESCALATE_HUMAN", "KB04")
        return result("wrong_person", "RAISE_TICKET", "KB04")
    if problem == "paid_twice":
        return result("paid_twice", "RAISE_TICKET", "KB13")
    if problem in ("not_delivered", "merchant_refund"):
        return result("not_delivered", "RAISE_TICKET", "KB13")
    return result("completed", "EXPLAIN", "KB03")


def _failed(p: Payment, today: date, result) -> Decision:
    if p.state == "NOT_DEBITED":
        return result("not_debited", "EXPLAIN", "KB03")
    note = "KB01" if p.kind == "P2P" else "KB02"
    due = reversal_deadline(p)
    late = max(0, ((p.reversed_on or today) - due).days)
    facts = dict(deadline=due, days_late=late, compensation=late * COMPENSATION_PER_DAY)
    if p.state == "REVERSED":
        if not late:
            return result("reversed_on_time", "EXPLAIN", note, **facts)
        if p.compensation_paid:
            return result("reversed_late_paid", "EXPLAIN", note, **facts)
        return result("reversed_late_unpaid", "RAISE_TICKET", note, **facts)
    if not late:
        return result("failed_waiting", "WAIT", note, **facts)
    if p.amount > HIGH_VALUE:
        return result("failed_overdue_high", "ESCALATE_HUMAN", note, **facts)
    return result("failed_overdue", "RAISE_TICKET", note, **facts)


def _refund(p: Payment, today: date, result) -> Decision:
    if p.refund_state == "COMPLETED":
        return result("refund_done", "EXPLAIN", "KB05")
    if p.refund_state == "INITIATED":
        check_on = p.refund_on + timedelta(days=REFUND_WAIT_DAYS)
        if today <= check_on:
            return result("refund_waiting", "WAIT", "KB05", check_again_on=check_on)
        return result("refund_overdue", "RAISE_TICKET", "KB05")
    return result("refund_not_started", "RAISE_TICKET", "KB05")
