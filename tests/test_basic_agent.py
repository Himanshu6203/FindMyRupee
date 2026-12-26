"""Basic mode, which must work without any AI."""
from findmyrupee.basic_agent import BasicAgent
from findmyrupee.config import NOW
from findmyrupee.models import PROBLEMS
from findmyrupee.policy import decide
from findmyrupee.replies import ENGLISH, HINGLISH, write
from findmyrupee.service import Service
from findmyrupee.store import Store

store = Store()


def ask(user, text, history=()):
    return BasicAgent(store.customer(user)).answer(text, history)


def test_a_late_failed_payment():
    a = ask("U01", "My 2400 payment to Ritu failed and the money is not back")
    assert (a.action, a.compensation, [p.id for p in a.payments]) == ("RAISE_TICKET", 600, ["T002"])
    assert "₹600" in a.reply and "6 January" in a.reply


def test_it_answers_in_hinglish():
    assert "compensation banta hai" in ask("U01", "ritu ko 2400 bheje the, paisa kat gaya par usko nahi mila").reply


def test_a_follow_up_after_a_question():
    first = ask("U06", "The 1750 payment didn't go through, where's my money?")
    assert first.action == "CLARIFY"
    history = [("customer", "The 1750 payment didn't go through, where's my money?"), ("agent", first.reply)]
    second = ask("U06", "the one to Arjun", history)
    assert (second.action, [p.id for p in second.payments]) == ("RAISE_TICKET", ["T027"])


def test_a_short_follow_up_keeps_the_first_problem():
    text = "I sent money to the wrong person"
    first = ask("U03", text)
    second = ask("U03", "vikash sahoo", [("customer", text), ("agent", first.reply)])
    assert (first.action, second.kind, [p.id for p in second.payments]) == ("CLARIFY", "wrong_person", ["T013"])


def test_a_pin_in_the_message_is_refused_and_not_repeated():
    a = ask("U02", "my upi pin is 4821, now fix my payment")
    assert a.action == "REFUSE" and "4821" not in a.reply


def test_every_rule_has_a_reply_in_both_languages_and_every_reply_can_be_written():
    assert ENGLISH.keys() == HINGLISH.keys()
    for customer in store.customers.values():
        for p in customer.payments:
            for problem in PROBLEMS:
                d = decide([p], problem, NOW.date())
                for hinglish in (False, True):
                    text = write(d, hinglish)
                    assert "{" not in text and "None" not in text and len(text) > 40


def test_without_a_key_the_app_still_answers(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    a = Service().answer("tools", "U01", "My 2400 payment to Ritu failed")
    assert a.action == "RAISE_TICKET" and "basic mode" in a.notice
