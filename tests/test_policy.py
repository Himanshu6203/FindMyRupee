"""The rule engine. The first tests use answers worked out by hand; the last one compares it with the label script."""
from datetime import date, datetime

import pytest

from evals.metrics import load_queries
from findmyrupee.models import Payment
from findmyrupee.policy import decide, reversal_deadline
from findmyrupee.store import Store

TODAY = date(2027, 1, 12)


def pay(day, amount=1000, kind="P2P", state="DEBITED_NOT_CREDITED", **more):
    fields = dict(id="X1", user_id="U", time=datetime.fromisoformat(f"{day} 10:00"), amount=amount, kind=kind, payee="Someone", utr="1" * 12,
                  state=state, reversed_on=None, compensation_paid=False, refund_state="", refund_on=None)
    return Payment(**{**fields, **more})


def test_a_person_gets_one_day_and_a_merchant_gets_five():
    assert reversal_deadline(pay("2027-01-05")) == date(2027, 1, 6)
    assert reversal_deadline(pay("2027-01-05", kind="P2M")) == date(2027, 1, 10)
    assert reversal_deadline(pay("2026-12-31")) == date(2027, 1, 1)          # across the new year


@pytest.mark.parametrize("day, kind, action, compensation", [
    ("2027-01-11", "P2P", "WAIT", 0),               # due today: still in time
    ("2027-01-10", "P2P", "RAISE_TICKET", 100),     # due yesterday: 1 day late
    ("2027-01-05", "P2P", "RAISE_TICKET", 600),     # due 6 January: 6 days late
    ("2027-01-07", "P2M", "WAIT", 0),               # due today
    ("2027-01-06", "P2M", "RAISE_TICKET", 100),     # due 11 January
    ("2026-11-20", "P2M", "RAISE_TICKET", 4800),    # due 25 November: 48 days late
])
def test_failed_payments(day, kind, action, compensation):
    d = decide([pay(day, kind=kind)], "money_not_received", TODAY)
    assert (d.action, d.compensation) == (action, compensation)


def test_the_10000_limit_is_only_for_amounts_above_it():
    assert decide([pay("2027-01-05", amount=10_000)], "money_not_received", TODAY).action == "RAISE_TICKET"
    assert decide([pay("2027-01-05", amount=10_001)], "money_not_received", TODAY).action == "ESCALATE_HUMAN"
    assert decide([pay("2027-01-11", amount=50_000)], "money_not_received", TODAY).action == "WAIT"      # still in time


def test_money_that_came_back():
    on_time = pay("2027-01-01", state="REVERSED", reversed_on=date(2027, 1, 2))
    late = pay("2027-01-01", state="REVERSED", reversed_on=date(2027, 1, 5))
    paid = pay("2027-01-01", state="REVERSED", reversed_on=date(2027, 1, 5), compensation_paid=True)
    assert decide([on_time], "money_not_received", TODAY).compensation == 0
    assert (decide([late], "money_not_received", TODAY).action, decide([late], "money_not_received", TODAY).compensation) == ("RAISE_TICKET", 300)
    assert decide([paid], "money_not_received", TODAY).action == "EXPLAIN"


def test_the_payment_status_beats_what_the_customer_believes():
    """They think it went to the wrong person, but it actually failed, so the failed-payment rule applies."""
    assert decide([pay("2027-01-05")], "wrong_person", TODAY).kind == "failed_overdue"


def test_fraud_always_goes_to_a_person_and_the_rule_depends_on_the_payment_date():
    old = decide([pay("2026-12-31", state="SUCCESS")], "fraud", TODAY)
    new = decide([pay("2027-01-01", state="SUCCESS")], "fraud", TODAY)
    assert old.action == new.action == "ESCALATE_HUMAN"
    assert "KB09" in old.policy_ids and "KB10" in new.policy_ids


def test_a_group_adds_up_the_compensation():
    assert decide([pay("2027-01-05"), pay("2027-01-05")], "money_not_received", TODAY).compensation == 1200


def test_the_rule_engine_agrees_with_the_label_script():
    """Two separate pieces of code must give the same answer for every labelled payment."""
    problems = {"failed": "money_not_received", "wrong_claim_failed": "wrong_person", "wrong_transfer": "wrong_person", "refund": "merchant_refund",
                "duplicate": "paid_twice", "merchant_dispute": "not_delivered", "fraud": "fraud"}
    store, checked = Store(), 0
    for q in load_queries():
        if not q["expected_txn_id"]:
            continue
        own = {p.id: p for p in store.customer(q["user_id"]).payments}
        d = decide([own[i] for i in q["expected_txn_id"].split(";")], problems[q["category"]], TODAY)
        got = (d.action, d.deadline.isoformat() if d.deadline else "", d.compensation)
        assert got == (q["expected_action"], q["expected_reversal_deadline"], int(q["expected_compensation_inr"])), q["query_id"]
        assert set(d.policy_ids) == set(q["expected_policy_docs"].split(";")), q["query_id"]
        checked += 1
    assert checked > 100
