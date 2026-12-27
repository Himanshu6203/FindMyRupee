"""Loads the simulated payments and finds the one a customer is talking about.

Safety rule: the agent only ever receives a Customer object, which holds that person's own payments.
It has no way to ask for anyone else's, whatever the customer or the AI model says.
"""
from __future__ import annotations

import csv
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from difflib import SequenceMatcher

from .config import DATA
from .models import Match, Payment


def _date(text: str) -> date | None:
    return date.fromisoformat(text) if text else None


class Store:
    def __init__(self, folder=DATA):
        with open(folder / "users.csv", encoding="utf-8") as f:
            users = list(csv.DictReader(f))
        with open(folder / "transactions.csv", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        payments = [
            Payment(id=r["txn_id"], user_id=r["user_id"], time=datetime.fromisoformat(r["txn_time"]), amount=int(r["amount"]),
                    kind=r["type"], payee=r["payee"], utr=r["utr"], state=r["state"], reversed_on=_date(r["reversed_on"]),
                    compensation_paid=r["compensation_paid"] == "YES", refund_state=r["refund_state"],
                    refund_on=_date(r["refund_initiated_on"]))
            for r in rows]
        self.customers = {
            u["user_id"]: Customer(u["user_id"], u["name"],
                                   sorted((p for p in payments if p.user_id == u["user_id"]), key=lambda p: p.time, reverse=True))
            for u in users}

    def customer(self, user_id: str) -> "Customer":
        return self.customers[user_id]


@dataclass
class Customer:
    id: str
    name: str
    payments: list[Payment]

    def find(self, problem: str, amounts=(), payees=(), reference: str = "", on: date | None = None) -> Match:
        """Finds the payment (or group of payments) that fits what the customer said."""
        if reference:
            wanted = reference.strip().upper()
            hits = [p for p in self.payments if wanted in (p.id, p.utr)]
            return Match("found", hits) if hits else Match("none", [], "This reference is not in this customer's account.")

        pool, notes = self.payments, []
        if amounts:
            hits = [p for p in pool if p.amount in amounts]
            if not hits:
                named = _by_name(pool, payees) if payees else []
                return Match("none", (named or _fitting(problem, pool))[:3], "No payment has this amount.")
            pool = hits
        if payees:
            hits = _by_name(pool, payees)
            if not hits:
                notes.append("No receiver with this name.")
            pool = hits or pool
        if on:
            hits = [p for p in pool if p.day == on] or [p for p in pool if on in (p.refund_on, p.reversed_on)]
            if not hits:
                notes.append("No payment on this date.")
            pool = hits or pool

        nothing_matched = (payees or on) and not amounts and len(notes) == bool(payees) + bool(on)
        if nothing_matched:
            return Match("none", _fitting(problem, self.payments)[:3], " ".join(notes))
        if amounts or payees or on:
            pool = _fitting(problem, pool) or pool
        else:
            pool = _fitting(problem, pool)

        if not pool:
            return Match("none", [], "No payment fits this problem.")
        if _one_issue(pool, amounts, payees):
            return Match("found", sorted(pool, key=lambda p: p.time), " ".join(notes))
        return Match("several", pool[:5], " ".join(notes))


def _similar(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def name_score(said: str, payee: str) -> float:
    """How well a name in the message fits a receiver, allowing for spelling mistakes. 1.0 is a perfect fit."""
    said, payee = said.lower().strip(), payee.lower()
    words = said.split()
    if not words:
        return 0.0
    by_word = sum(max(_similar(w, part) for part in payee.split()) for w in words) / len(words)
    return max(by_word, _similar(said.replace(" ", ""), payee.replace(" ", "")))


def _by_name(pool: list[Payment], names) -> list[Payment]:
    keep = []
    for name in names:
        scores = {p.id: name_score(name, p.payee) for p in pool}
        best = max(scores.values(), default=0)
        if best >= 0.75:
            keep += [i for i, s in scores.items() if s >= best - 0.08]
    return [p for p in pool if p.id in keep]


def _fitting(problem: str, pool: list[Payment]) -> list[Payment]:
    """Payments whose status fits the kind of problem the customer described."""
    if problem == "money_not_received":
        return [p for p in pool if p.state != "SUCCESS"]
    if problem == "wrong_person":
        return [p for p in pool if p.state == "SUCCESS" and p.kind == "P2P"]
    if problem == "merchant_refund":
        return [p for p in pool if p.refund_state]
    if problem == "not_delivered":
        return [p for p in pool if p.state == "SUCCESS" and p.kind == "P2M" and not p.refund_state]
    if problem == "fraud":
        return [p for p in pool if p.state == "SUCCESS"]
    if problem != "paid_twice":
        return pool                 # the customer did not say what is wrong
    # Same receiver and amount more than once. If one attempt failed, that is the one to fix.
    count = Counter((p.payee, p.amount) for p in pool)
    repeats = [p for p in pool if count[(p.payee, p.amount)] > 1]
    return [p for p in repeats if p.state != "SUCCESS"] or repeats


def _one_issue(pool: list[Payment], amounts, payees) -> bool:
    """True when the payments can be handled together: one payment, repeats, or several the customer listed."""
    if len(pool) == 1 or len({(p.payee, p.amount, p.state) for p in pool}) == 1:
        return True
    listed_amounts = len(set(amounts)) > 1 and sorted(set(amounts)) == sorted(p.amount for p in pool)
    listed_names = len(payees) > 1 and len({p.payee for p in pool}) == len(pool) == len(payees)
    return listed_amounts or listed_names
