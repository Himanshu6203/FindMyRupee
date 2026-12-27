"""What the look-up and search tools tell the AI."""
import pytest

from findmyrupee.notes import NoteSearch, load_notes
from findmyrupee.store import Store
from findmyrupee.tools import Toolbox

store, notes = Store(), load_notes()


def look_up(user_id, message, **details):
    return Toolbox(store.customer(user_id), notes, NoteSearch(notes), message).run("look_up_payment", details)


def test_a_name_shared_by_two_payments_leads_to_a_question_not_a_guess():
    result = look_up("U07", "ramesh wala payment dekho", problem="not_stated", receivers=["Ramesh"])
    assert "required_action" not in result
    assert {p["to"] for p in result["payments_it_could_be"]} == {"Ramesh Yadav", "Ramesh Yadaw"}
    assert "CLARIFY" in result["next"] and "what went wrong" in result["next"]


def test_one_matching_payment_is_answered_by_its_real_status():
    result = look_up("U06", "GreenGrocer payment?", problem="not_stated", receivers=["GreenGrocer"])
    assert result["match"] == "found" and result["required_action"] == "WAIT"


def test_a_reference_passed_as_an_amount_still_finds_the_payment():
    p = store.customer("U01").payments[0]
    result = look_up("U01", f"utr {p.utr} not received", problem="money_not_received", amounts=[int(p.utr)])
    assert result["match"] == "found" and result["payments"][0]["reference"] == p.utr


def test_fraud_dates_and_amounts_come_from_code():
    result = look_up(next(c.id for c in store.customers.values() if any(p.id == "T020" for p in c.payments)), "9800 fraud", problem="fraud", amounts=[9800])
    assert "by 13 January 2027" in result["reporting"] and "₹8,330" in result["small_fraud_compensation"]      # paid on 9 January
    old = look_up("U06", "4200 lucky draw scam", problem="fraud", amounts=[4200])      # paid on 31 December 2026: older rules, no fixed date
    assert "probably passed" in old["reporting"] and "small_fraud_compensation" not in old


@pytest.mark.parametrize("question, note", [
    ("If a shop payment fails, how many days does the bank have?", "KB02"),
    ("shop payment fails bank time limit days", "KB02"),
    ("a store payment is failing, when is the money due back", "KB02"),
    ("failed payment to a friend, how long can the bank take", "KB01"),
    ("dukaan ka payment fail ho to paise kitne din mein aate hain", "KB02"),
    ("how soon should fraud be reported to the bank", "KB10"),
    ("When can I go to the RBI Ombudsman", "KB07"),
    ("can a wrong transfer be reversed", "KB04"),
])
def test_general_questions_find_the_right_note(question, note):
    assert note in [n.id for n in NoteSearch(notes).search(question)]
