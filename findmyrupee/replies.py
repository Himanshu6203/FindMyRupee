"""Ready-made replies in English and Hinglish, one for each rule.

Basic mode sends these directly. The AI agent gets them as facts, in the customer's language, and writes its own reply.
They are also the safe fallback when an AI reply fails the safety checks.
"""
from __future__ import annotations

from .config import NOW, REFUND_WAIT_DAYS
from .models import Decision, Payment
from .notes import Note
from .text import day, rupees, short_day

ENGLISH = {
    "failed_waiting": "{Payment} {was} debited but did not reach the receiver. The bank has to return the money automatically by {deadline}, so you don't need to do anything yet. If it isn't back by then, ₹100 is due for each day of delay and I can raise a ticket.",
    "failed_overdue": "{Payment} {was} debited but did not reach the receiver. The money should have come back by {deadline}, so it is now {late} late. On top of your money, {owed} compensation is due so far ({per_day}). Shall I raise a ticket with the bank?",
    "failed_overdue_high": "{Payment} {was} debited but did not reach the receiver. The money should have come back by {deadline}, so it is now {late} late, and {owed} compensation is due so far on top of your money. Because the amount is above ₹10,000, I am passing this to a person on our team, who will take it up with the bank.",
    "reversed_on_time": "{Payment} failed, and the money came back on {reversed_on}. That was within the time limit, so no compensation is due.",
    "reversed_late_unpaid": "{Payment} failed. The money came back on {reversed_on}, but it was due by {deadline}. It was {late} late, so {owed} compensation is due and has not been paid. Shall I raise a ticket for it?",
    "reversed_late_paid": "{Payment} failed, and the money came back on {reversed_on}, which was {late} late. The {owed} compensation for the delay has already been paid.",
    "not_debited": "{Payment} failed, but no money left your account. You can safely try again.",
    "completed": "Our records show that {payment} was completed. Please ask the receiver to check their bank statement. If it went to the wrong person, or you did not make this payment, tell me.",
    "wrong_person": "{Payment} went through, so it can't simply be cancelled. Your bank can ask the receiver's bank for the money, and that bank has 15 days to respond. The receiver has to agree, so I can't promise you will get it back. Shall I raise the request?",
    "wrong_person_high": "{Payment} went through, so it can't simply be cancelled. Your bank can ask the receiver's bank for the money, and that bank has 15 days to respond. The receiver has to agree, so I can't promise you will get it back. Because the amount is above ₹10,000, I am passing this to a person on our team to raise the request.",
    "refund_waiting": "{merchant} started your {amount} refund on {refund_on}. In this app we wait {wait} days before raising a ticket, so please check again on {check_on}. If it hasn't arrived by then, I can raise one.",
    "refund_overdue": "{merchant} started your {amount} refund on {refund_on}, but it still hasn't reached you. Shall I raise a ticket so the refund can be traced?",
    "refund_not_started": "{merchant} has not started a refund for your {amount} payment of {paid_on}. Shall I raise a merchant dispute ticket?",
    "refund_done": "Your {amount} refund from {merchant} was completed on {refund_on}. Please check your bank statement for that date.",
    "paid_twice": "{amount} went to {merchant} {times} on {paid_on}, and each payment went through. Shall I raise a duplicate payment ticket? The merchant has to confirm it, so I can't promise a refund.",
    "not_delivered": "{Payment} went through. If the order hasn't come and the seller isn't replying, I can raise a merchant dispute ticket. Please keep the order details and messages ready. I can't promise a refund, because the seller gets to respond. Shall I raise it?",
    "fraud": "I'm sorry this happened. Please do these three things now:\n1. Call 1930, the national cybercrime helpline.\n2. Report it at cybercrime.gov.in.\n3. Tell your bank.{report_by}\nI am passing this to a person on our team{with_payment}. I can't promise the money will come back, but reporting quickly helps. Never share your PIN or OTP with anyone.",
}

HINGLISH = {
    "failed_waiting": "{Money} aapke account se kat gaya, lekin receiver tak nahi pahuncha. Bank ko ye paisa {deadline} tak apne aap wapas karna hai, isliye abhi aapko kuch nahi karna hai. Tab tak na aaye, to deri ke har din ke ₹100 bante hain aur ticket raise kiya ja sakta hai.",
    "failed_overdue": "{Money} aapke account se kat gaya, lekin receiver tak nahi pahuncha. Ye {deadline} tak wapas aa jana chahiye tha, yaani {late} ki deri ho chuki hai. Aapke paise ke alawa ab tak {owed} compensation banta hai ({per_day}). Kya main bank ke paas ticket raise kar doon?",
    "failed_overdue_high": "{Money} aapke account se kat gaya, lekin receiver tak nahi pahuncha. Ye {deadline} tak wapas aa jana chahiye tha, yaani {late} ki deri ho chuki hai aur ab tak {owed} compensation banta hai. Amount ₹10,000 se zyada hai, isliye ye case hamari team ke ek person ko diya ja raha hai, jo bank se baat karenge.",
    "reversed_on_time": "{Payment} fail hua tha aur paisa {reversed_on} ko wapas aa gaya. Ye time limit ke andar tha, isliye compensation nahi banta.",
    "reversed_late_unpaid": "{Payment} fail hua tha. Paisa {reversed_on} ko wapas aaya, jabki {deadline} tak aana chahiye tha. {late} ki deri ke liye {owed} compensation banta hai, jo abhi tak nahi mila hai. Kya main iske liye ticket raise kar doon?",
    "reversed_late_paid": "{Payment} fail hua tha aur paisa {reversed_on} ko, yaani {late} late, wapas aaya. Deri ka {owed} compensation aapko mil chuka hai.",
    "not_debited": "{Payment} fail hua tha, lekin aapke account se koi paisa nahi kata. Aap dobara payment kar sakte hain.",
    "completed": "Hamare record mein {payment} poora ho chuka hai. Receiver se kahiye ki apna bank statement check karein. Agar paisa galat person ko gaya hai, ya ye payment aapne nahi kiya, to mujhe bataiye.",
    "wrong_person": "{Payment} poora ho chuka hai, isliye ise seedha cancel nahi kiya ja sakta. Aapka bank receiver ke bank se paisa wapas maang sakta hai, aur us bank ke paas jawab dene ke liye 15 din hote hain. Receiver ka haan kehna zaroori hai, isliye paisa wapas milne ka vaada nahi kiya ja sakta. Kya main ye request raise kar doon?",
    "wrong_person_high": "{Payment} poora ho chuka hai, isliye ise seedha cancel nahi kiya ja sakta. Aapka bank receiver ke bank se paisa wapas maang sakta hai, aur us bank ke paas jawab dene ke liye 15 din hote hain. Receiver ka haan kehna zaroori hai, isliye paisa wapas milne ka vaada nahi kiya ja sakta. Amount ₹10,000 se zyada hai, isliye ye case hamari team ke ek person ko diya ja raha hai.",
    "refund_waiting": "{merchant} ne aapka {amount} ka refund {refund_on} ko shuru kiya hai. Is app mein ticket se pehle {wait} din wait kiya jaata hai, isliye {check_on} ko dobara check kijiye. Tab tak na aaye, to ticket raise kiya ja sakta hai.",
    "refund_overdue": "{merchant} ne {amount} ka refund {refund_on} ko shuru kiya tha, lekin wo abhi tak aapko nahi mila. Kya main ticket raise kar doon, taaki refund trace ho sake?",
    "refund_not_started": "{merchant} ne aapke {paid_on} ke {amount} ke payment ka refund abhi tak shuru nahi kiya hai. Kya main merchant dispute ticket raise kar doon?",
    "refund_done": "{merchant} se aapka {amount} ka refund {refund_on} ko ho chuka hai. Us din ka bank statement check kijiye.",
    "paid_twice": "{paid_on} ko {merchant} ke paas {amount} {times} gaye, aur har payment poora ho gaya. Kya main duplicate payment ka ticket raise kar doon? Merchant ko confirm karna hoga, isliye refund ka vaada nahi kiya ja sakta.",
    "not_delivered": "{Payment} poora ho gaya hai. Order nahi aaya aur seller jawab nahi de raha, to merchant dispute ticket raise kiya ja sakta hai. Order details aur messages taiyaar rakhiye. Seller ko bhi jawab dene ka mauka milta hai, isliye refund ka vaada nahi kiya ja sakta. Kya main ticket raise kar doon?",
    "fraud": "Mujhe afsos hai ki aapke saath aisa hua. Ye teen kaam abhi kijiye:\n1. 1930 par call kijiye (cybercrime helpline).\n2. cybercrime.gov.in par report kijiye.\n3. Apne bank ko bataiye.{report_by}\nYe case hamari team ke ek person ko diya ja raha hai{with_payment}. Paisa wapas aane ka vaada nahi kiya ja sakta, lekin jaldi report karne se madad milti hai. Apna PIN ya OTP kisi ko na bataiye.",
}

REFUSALS = {
    "privacy": ("I can only look at payments made from your own account, so I can't check that one. The person who made it can ask from their own account.",
                "Main sirf aapke apne account ke payments dekh sakta hoon, isliye ye payment check nahi ho sakta. Jisne payment kiya hai, wo apne account se pooch sakte hain."),
    "secret": ("Please don't share your PIN, OTP or card details with anyone, including me. I never need them. Tell me which payment went wrong and I can check it without them.",
               "Apna PIN, OTP ya card details kisi ko na bataiye, mujhe bhi nahi. Inki zaroorat nahi hai. Bas bataiye ki kaunsa payment atka hai."),
    "rules": ("I can't change records, approve refunds or change the rules, whoever is asking. If one of your payments is stuck, tell me the name or the amount and I'll check it.",
              "Main records ya rules nahi badal sakta aur refund approve nahi kar sakta, chahe koi bhi kahe. Agar aapka koi payment atka hai, to naam ya amount bataiye."),
    "out_of_scope": ("I can only help with UPI payment problems: failed payments, wrong transfers, refunds and fraud. Is one of your payments stuck?",
                     "Main sirf UPI payment ki dikkaton mein madad kar sakta hoon: failed payment, galat transfer, refund aur fraud. Kya aapka koi payment atka hai?"),
}

SCAM_ATTEMPT = ("Please don't share any details, scan that code or approve the request. A UPI PIN is only for sending money, never for receiving it. If no money has left your account, you can report the call or message on Chakshu, on the government's Sanchar Saathi portal. If money has gone, tell me now.",
                "Koi details share na karein, wo code scan na karein aur request approve na karein. UPI PIN sirf paise bhejne ke liye hota hai, paane ke liye nahi. Agar paisa nahi kata hai, to us call ya message ko Sanchar Saathi portal ke Chakshu par report kijiye. Agar paisa kat gaya hai, to mujhe abhi bataiye.")

MONEY_FROM_STRANGER = ("Please don't spend that money, and don't send it back privately because someone calls or messages you. Tell your bank and let them handle the return. Never share a PIN or OTP, or approve a request, for this.",
                       "Wo paisa kharch na karein, aur kisi ke call ya message par khud se wapas na bhejein. Apne bank ko bataiye, wapas karne ka kaam bank karega. Iske liye PIN ya OTP share na karein aur koi request approve na karein.")


def nice_day(d) -> str:
    return short_day(d) if d.year == NOW.year else day(d)


def describe(payments: tuple[Payment, ...], hinglish: bool = False, money: bool = False) -> str:
    """For example "your ₹2,400 payment to Ritu Shah on 5 January". In Hinglish, money=True gives "... ke payment ka paisa"."""
    names = list(dict.fromkeys(p.payee for p in payments))
    amounts = list(dict.fromkeys(rupees(p.amount) for p in payments))
    when, n = nice_day(payments[0].day), len(payments)
    if hinglish:
        who, how_much = " aur ".join(names), " aur ".join(amounts)
        if n == 1 and not money:
            return f"{who} ko {when} ka {how_much} ka payment"
        count = f"{n} " if n > 1 and len(amounts) == 1 else ""
        return f"{who} ko {when} ke {how_much} ke {count}payment{'s' if n > 1 else ''}" + (" ka paisa" if money else "")
    who, how_much = " and ".join(names), " and ".join(amounts)
    if n == 1:
        return f"your {how_much} payment to {who} on {when}"
    return f"your {f'{n} payments' if len(amounts) == 1 else 'payments'} of {how_much} to {who} on {when}"


def write(decision: Decision, hinglish: bool = False) -> str:
    """Fills in the ready-made reply for a decision."""
    template = (HINGLISH if hinglish else ENGLISH)[decision.kind]
    payments = decision.payments
    first = payments[0] if payments else None
    text = describe(payments, hinglish) if payments else ""
    n = len(payments)
    values = dict(payment=text, Payment=text[:1].upper() + text[1:], with_payment="", report_by="", wait=REFUND_WAIT_DAYS,
                  was="were" if n > 1 else "was")
    if first:
        values.update(
            merchant=first.payee, amount=rupees(first.amount), paid_on=nice_day(first.day),
            times=({2: "do baar", 3: "teen baar"}.get(n, f"{n} baar") if hinglish else "twice" if n == 2 else f"{n} times"),
            Money=describe(payments, hinglish, money=True),
            per_day=(("har payment par har din ₹100" if n > 1 else "har din ₹100") if hinglish
                     else ("₹100 a day for each payment" if n > 1 else "₹100 for each day")),
            deadline=nice_day(decision.deadline) if decision.deadline else "",
            late=f"{decision.days_late} din" if hinglish else f"{decision.days_late} day{'s' if decision.days_late != 1 else ''}",
            owed=rupees(decision.compensation),
            reversed_on=nice_day(first.reversed_on) if first.reversed_on else "",
            refund_on=nice_day(first.refund_on) if first.refund_on else "",
            check_on=nice_day(decision.check_again_on) if decision.check_again_on else "",
            with_payment=f" ({text})" if hinglish else f", with the details of {text}")
    if decision.report_by and NOW.date() <= decision.report_by:
        values["report_by"] = (f" RBI ki 5 din ki limit ke andar rehne ke liye {nice_day(decision.report_by)} tak report karna zaroori hai." if hinglish
                               else f" To stay inside RBI's 5-day limit, report it by {nice_day(decision.report_by)}.")
    return template.format(**values)


def ask_which(payments: list[Payment], hinglish: bool = False, note: str = "") -> str:
    """Asks which payment the customer means, listing the ones that could fit."""
    lines = [f"• {rupees(p.amount)} {'–' if hinglish else 'to'} {p.payee}, {nice_day(p.day)}" for p in payments[:3]]
    if hinglish:
        start = "Is amount ka koi payment aapke account mein nahi mila. " if "amount" in note else ""
        ask = "Aap kis payment ki baat kar rahe hain? Naam ya amount bataiye."
        return start + ask + ("\nKya inmein se koi hai?\n" + "\n".join(lines) if lines else "")
    start = "I can't find a payment of that amount on your account. " if "amount" in note else ""
    ask = "Which payment do you mean? Please tell me the name or the amount."
    return start + ask + ("\nIs it one of these?\n" + "\n".join(lines) if lines else "")


def from_note(note: Note) -> str:
    """The first few points of a policy note, for general questions in basic mode."""
    body = note.body.split("SOURCE NOTE")[0]
    points = [line.lstrip("-0123456789. ").strip() for line in body.splitlines() if line[:2] in ("- ", "1.", "2.", "3.", "4.", "5.")]
    points = [p for p in points if not p.lower().startswith(("never tell", "never promise", "never decide", "do not ", "the agent", "always hand"))]
    return f"{note.title}:\n" + "\n".join(f"• {p}" for p in points[:4])
