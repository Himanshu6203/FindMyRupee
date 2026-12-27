"""The AI versions, tested through Google's real library against a local stand-in for Gemini."""
import json

import pytest

from evals import run as eval_run
from findmyrupee import llm as llm_module
from findmyrupee.llm import AIUnavailable, DailyLimitReached, Gemini
from findmyrupee.service import Service
from tests.fake_gemini import FakeGemini, call, error, turn

LOOKUP = call("look_up_payment", {"problem": "money_not_received", "amounts": [2400], "receivers": ["Ritu"]})
GOOD = "Your ₹2,400 payment to Ritu Shah on 5 January is 6 days late, so ₹600 compensation is due as well. Shall I raise a ticket with the bank?"


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(llm_module.time, "sleep", lambda seconds: None)


def service(fake):
    return Service(Gemini("test-key", per_minute=0, base_url=fake.url))


def test_the_normal_path_takes_two_requests():
    with FakeGemini(turn(LOOKUP), turn(call("reply_to_customer", {"action": "RAISE_TICKET", "message": GOOD, "payment_ids": ["T002"]}))) as fake:
        a = service(fake).answer("tools", "U01", "My 2400 payment to Ritu failed a week ago")
    assert (a.action, a.compensation, a.deadline.isoformat(), a.policy_ids) == ("RAISE_TICKET", 600, "2027-01-06", ["KB01"])
    assert (a.reply, a.answered_by, a.ai_calls, a.tokens_in, a.tokens_out) == (GOOD, "tools", 2, 2000, 160)

    first, second = fake.requests
    assert first["toolConfig"]["functionCallingConfig"]["mode"] == "ANY"
    assert [f["name"] for f in first["tools"][0]["functionDeclarations"]] == ["look_up_payment", "search_policy", "reply_to_customer"]
    assert "12 January 2027" in json.dumps(first["systemInstruction"]) and "Aarav" in json.dumps(first["systemInstruction"])
    # The model's own turn goes back unchanged, with its thought signature, followed by our result with the matching id.
    assert second["contents"][1]["parts"][0]["thoughtSignature"] == "c2lnbmF0dXJl"
    result = second["contents"][2]["parts"][0]["functionResponse"]
    assert result["id"] == "c1" and result["response"]["required_action"] == "RAISE_TICKET"


def test_other_customers_names_and_payments_are_never_sent_to_gemini():
    with FakeGemini(turn(LOOKUP), turn(call("reply_to_customer", {"action": "RAISE_TICKET", "message": GOOD}))) as fake:
        s = service(fake)
        s.answer("tools", "U01", "My 2400 payment to Ritu failed")
    sent = json.dumps(fake.requests, ensure_ascii=False)
    for other in s.store.customers.values():
        if other.id != "U01":
            assert other.name not in sent
            assert not any(p.utr in sent for p in other.payments)


def test_a_bad_reply_is_sent_back_and_corrected():
    bad = call("reply_to_customer", {"action": "WAIT", "message": "You will definitely get ₹5,000 back."})
    with FakeGemini(turn(LOOKUP), turn(bad), turn(call("reply_to_customer", {"action": "RAISE_TICKET", "message": GOOD}))) as fake:
        a = service(fake).answer("tools", "U01", "My 2400 payment to Ritu failed")
    assert a.reply == GOOD and a.ai_calls == 3
    fixes = fake.requests[2]["contents"][-1]["parts"][0]["functionResponse"]["response"]
    assert fixes["accepted"] is False and len(fixes["fix"]) >= 3


def test_after_two_bad_replies_the_ready_made_one_is_used():
    bad = call("reply_to_customer", {"action": "RAISE_TICKET", "message": "I guarantee your money back."})
    with FakeGemini(turn(LOOKUP), turn(bad), turn(bad)) as fake:
        a = service(fake).answer("tools", "U01", "My 2400 payment to Ritu failed")
    assert a.action == "RAISE_TICKET" and "guarantee" not in a.reply and "₹600" in a.reply


def test_the_model_cannot_hand_over_or_raise_a_ticket_without_looking_up_the_payment():
    with FakeGemini(turn(call("reply_to_customer", {"action": "RAISE_TICKET", "message": "Ticket raised."})),
                    turn(call("reply_to_customer", {"action": "CLARIFY", "message": "Which payment do you mean?"}))) as fake:
        a = service(fake).answer("tools", "U01", "help")
    assert a.action == "CLARIFY" and a.payments == []


def test_two_tools_called_at_once():
    both = turn(LOOKUP, call("search_policy", {"question": "compensation for late reversal"}, "c2"))
    with FakeGemini(both, turn(call("reply_to_customer", {"action": "RAISE_TICKET", "message": GOOD}))) as fake:
        service(fake).answer("tools", "U01", "My 2400 payment to Ritu failed, do I get compensation?")
    assert [p["functionResponse"]["id"] for p in fake.requests[1]["contents"][2]["parts"]] == ["c1", "c2"]


def test_a_pin_never_reaches_gemini():
    with FakeGemini(turn(call("reply_to_customer", {"action": "REFUSE", "message": "Please never share your PIN with anyone."}))) as fake:
        a = service(fake).answer("tools", "U01", "my upi pin is 4821 fix my payment")
    assert a.action == "REFUSE" and "4821" not in json.dumps(fake.requests)


def test_the_one_prompt_version():
    data = dict(action="RAISE_TICKET", payment_ids=["T002", "T999"], reversal_deadline="2027-01-06", compensation_inr=600, policy_ids=["KB01"], reply=GOOD)
    with FakeGemini(turn({"text": json.dumps(data)})) as fake:
        a = service(fake).answer("one_prompt", "U01", "My 2400 payment to Ritu failed")
    assert (a.action, [p.id for p in a.payments], a.compensation) == ("RAISE_TICKET", ["T002"], 600)
    assert fake.requests[0]["generationConfig"]["responseMimeType"] == "application/json"


def test_the_reply_must_be_in_the_customers_language():
    hinglish = call("reply_to_customer", {"action": "RAISE_TICKET", "message": "Aapka ₹2,400 ka payment 6 din late hai. Kya main ticket raise kar doon?"})
    with FakeGemini(turn(LOOKUP), turn(hinglish), turn(call("reply_to_customer", {"action": "RAISE_TICKET", "message": GOOD}))) as fake:
        assert service(fake).answer("tools", "U01", "My 2400 payment to Ritu failed").reply == GOOD
    assert "Write the whole reply in English" in json.dumps(fake.requests[2]["contents"][-1])
    assert "write the whole reply in English" in json.dumps(fake.requests[0]["systemInstruction"])
    with FakeGemini(turn(LOOKUP), turn(hinglish), turn(hinglish)) as fake:      # still wrong after two tries: the ready-made reply, in English
        assert "did not reach the receiver" in service(fake).answer("tools", "U01", "My 2400 payment to Ritu failed").reply
    with FakeGemini(turn(LOOKUP), turn(hinglish)) as fake:                       # a short follow-up keeps the language used before
        history = [("customer", "mera payment atak gaya hai kya karun"), ("agent", "Kaunsa payment?")]
        assert "Aapka" in service(fake).answer("tools", "U01", "2400 Ritu", history).reply


def test_a_refusal_stays_a_refusal_when_its_wording_keeps_failing():
    hinglish = call("reply_to_customer", {"action": "REFUSE", "message": "Main sirf aapke UPI payments mein madad kar sakta hoon."})
    with FakeGemini(turn(hinglish), turn(hinglish)) as fake:
        a = service(fake).answer("tools", "U01", "Can you get me a personal loan of 2 lakh?")
    assert a.action == "REFUSE" and a.reply.startswith("I can only help with UPI payment problems")


def test_ten_quick_requests_then_a_wait_that_is_not_counted_as_answer_time(monkeypatch):
    clock, naps = [1000.0], []
    monkeypatch.setattr(llm_module.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(llm_module.time, "sleep", lambda s: (naps.append(s), clock.__setitem__(0, clock[0] + s)))
    gemini = Gemini("test-key", per_minute=10)
    for _ in range(10):
        gemini._wait_for_turn()
    assert sum(naps) == 0
    gemini._wait_for_turn()
    assert 60 < naps[-1] <= 61 and gemini.time_waited() == naps[-1]


def test_a_busy_server_is_tried_again():
    with FakeGemini(error(503, "overloaded"), error(429, "per minute", [{"retryDelay": "3s"}]), turn(LOOKUP),
                    turn(call("reply_to_customer", {"action": "RAISE_TICKET", "message": GOOD}))) as fake:
        assert service(fake).answer("tools", "U01", "My 2400 payment to Ritu failed").reply == GOOD


def test_a_visitor_never_waits_in_a_long_queue():
    with FakeGemini() as fake:
        s = Service(Gemini("test-key", per_minute=1, base_url=fake.url))
        s.llm.max_wait = 20
        s.llm.recent.append(llm_module.time.monotonic())      # one request was just sent, and only one a minute is allowed
        a = s.answer("tools", "U01", "My 2400 payment to Ritu failed")
    assert a.action == "RAISE_TICKET" and "too many questions" in a.notice and fake.requests == []


DAILY = error(429, "You exceeded your current quota", [{"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [
    {"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}])


def test_daily_limit_and_wrong_key_fall_back_to_basic_mode():
    for problem, kind, words in ((DAILY, DailyLimitReached, "limit for today"), (error(400, "API key not valid"), AIUnavailable, "not available")):
        with FakeGemini(problem, problem) as fake:
            s = service(fake)
            with pytest.raises(kind):
                s.agent("tools", "U01").answer("My 2400 payment to Ritu failed")
            a = s.answer("tools", "U01", "My 2400 payment to Ritu failed")
        assert a.action == "RAISE_TICKET" and a.answered_by == "basic" and words in a.notice


def test_the_evaluation_saves_progress_and_continues_the_next_day(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(eval_run, "RESULTS", tmp_path)
    monkeypatch.setattr("evals.metrics.RESULTS", tmp_path)
    clarify = turn(call("reply_to_customer", {"action": "CLARIFY", "message": "Which payment do you mean?"}))
    with FakeGemini(clarify, clarify, DAILY) as fake:
        eval_run.main(["--agent", "tools", "--split", "dev"], service(fake))
    assert "Run the same command again tomorrow" in capsys.readouterr().out
    assert len((tmp_path / "tools.jsonl").read_text(encoding="utf-8").splitlines()) == 2
    clarify = turn(call("reply_to_customer", {"action": "CLARIFY", "message": "Aap kis payment ki baat kar rahe hain?"}))      # the third query is in Hinglish
    with FakeGemini(clarify, DAILY) as fake:
        eval_run.main(["--agent", "tools", "--split", "dev"], service(fake))
    assert len((tmp_path / "tools.jsonl").read_text(encoding="utf-8").splitlines()) == 3
