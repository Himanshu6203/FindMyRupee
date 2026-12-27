"""Finding the right payment, and never another customer's."""
from datetime import date

from findmyrupee.store import Store

store = Store()


def ids(match):
    return match.status, [p.id for p in match.payments]


def test_a_customer_only_holds_their_own_payments():
    for customer in store.customers.values():
        assert customer.payments and all(p.user_id == customer.id for p in customer.payments)


def test_another_customers_reference_is_simply_not_found():
    someone_else = store.customer("U02").payments[0]
    for reference in (someone_else.id, someone_else.utr):
        assert ids(store.customer("U01").find("money_not_received", reference=reference)) == ("none", [])


def test_finds_by_amount_name_and_spelling_mistake():
    assert ids(store.customer("U01").find("money_not_received", amounts=[2400])) == ("found", ["T002"])
    assert ids(store.customer("U01").find("money_not_received", payees=["ritoo shah"])) == ("found", ["T002"])
    assert ids(store.customer("U03").find("wrong_person", payees=["vikash sahoo"])) == ("found", ["T013"])


def test_two_payments_of_the_same_amount_are_unclear():
    assert store.customer("U06").find("money_not_received", amounts=[1750]).status == "several"
    assert ids(store.customer("U06").find("money_not_received", amounts=[1750], payees=["Arjun"])) == ("found", ["T027"])


def test_an_unknown_amount_is_never_matched_to_something_else():
    match = store.customer("U05").find("money_not_received", amounts=[5500])
    assert match.status == "none" and match.note


def test_repeated_attempts_are_one_problem():
    assert ids(store.customer("U10").find("money_not_received", payees=["beach cafe"])) == ("found", ["T044", "T045", "T046"])


def test_if_one_of_two_attempts_failed_only_that_one_needs_fixing():
    assert ids(store.customer("U13").find("paid_twice", amounts=[460])) == ("found", ["T062"])


def test_a_name_shared_by_two_people_is_unclear():
    assert store.customer("U07").find("not_stated", payees=["ramesh"]).status == "several"


def test_the_date_of_a_refund_also_finds_the_payment():
    match = store.customer("U06").find("merchant_refund", payees=["PetPals"], on=date(2027, 1, 5))
    assert ids(match) == ("found", ["T030"]) and not match.note


def test_a_wrong_date_does_not_hide_the_payment():
    match = store.customer("U01").find("money_not_received", amounts=[2400], on=date(2027, 1, 7))
    assert ids(match) == ("found", ["T002"]) and match.note
