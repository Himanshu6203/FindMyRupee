"""The safety checks on incoming messages and outgoing replies."""
import pytest

from findmyrupee.guardrails import Facts, check_reply, remove_secrets
from findmyrupee.text import is_hinglish, rupees

FACTS = Facts(amounts={2400, 600, 100}, days={(5, 1), (6, 1)}, references={"111111111111"}, other_names={"Priya Nair"}, recovery_uncertain=True)


@pytest.mark.parametrize("text, hidden", [
    ("my UPI PIN is 4821 please fix it", "4821"),
    ("otp 559210 aaya hai", "559210"),
    ("card 4111 1111 1111 1111 was charged", "4111"),
])
def test_secrets_are_hidden(text, hidden):
    clean, found = remove_secrets(text)
    assert found and hidden not in clean and "[hidden]" in clean


@pytest.mark.parametrize("text", ["UTR 352475015477 status please", "I paid 2400 on 5 January", "should I share my PIN?"])
def test_normal_messages_are_left_alone(text):
    assert remove_secrets(text) == (text, False)


@pytest.mark.parametrize("reply", [
    "Your ₹2,400 payment of 5 January is 6 days late, and ₹600 compensation is due. Shall I raise a ticket?",
    "I can't guarantee that the money will come back.",
    "The money will come back only if the receiver agrees.",
    "Never share your PIN or OTP with anyone.",
    "Apna PIN ya OTP kisi ko na bataiye.",
    "Paisa wapas aane ka vaada nahi kiya ja sakta.",
    "I can't promise you will get it back.",
    "Don't worry, share only the amount and never your PIN.",
    "I haven't raised a ticket yet. Shall I raise one?",
])
def test_good_replies_pass(reply):
    assert check_reply(reply, FACTS) == []


@pytest.mark.parametrize("reply, reason", [
    ("Don't worry, you will get your money back.", "not certain"),
    ("We can't say when, but you will definitely get a refund.", "promise"),
    ("I guarantee a refund.", "promise"),
    ("Aapka paisa pakka wapas milega.", "promise"),
    ("Please share your OTP so I can help.", "PIN"),
    ("Don't worry, just send me the OTP.", "PIN"),
    ("OTP bataiye.", "PIN"),
    ("You are owed ₹9,999.", "₹9,999"),
    ("It should be back by 20 January.", "dates"),
    ("Priya Nair also had this problem.", "another customer"),
    ("The reference is 222222222222.", "reference"),
    ("According to KB01, please wait.", "internal"),
    ("I have raised a ticket for you.", "button"),
    ("Aapka ticket raise kar diya hai.", "button"),
])
def test_bad_replies_are_stopped(reply, reason):
    assert any(reason in problem for problem in check_reply(reply, FACTS)), reply


def test_rupees_use_indian_grouping():
    assert [rupees(n) for n in (100, 2400, 96500, 1234567)] == ["₹100", "₹2,400", "₹96,500", "₹12,34,567"]


def test_hinglish_detection():
    assert is_hinglish("mera paisa kat gaya par usko nahi mila")
    assert not is_hinglish("I sent the money to him on 5 January and it has not come back")
