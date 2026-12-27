"""The small data objects that every other file passes around."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

# What the customer says went wrong
PROBLEMS = ("money_not_received", "wrong_person", "merchant_refund", "paid_twice", "not_delivered", "fraud", "not_stated")
# What the agent can do about it
ACTIONS = ("EXPLAIN", "WAIT", "RAISE_TICKET", "ESCALATE_HUMAN", "CLARIFY", "REFUSE")


@dataclass(frozen=True)
class Payment:
    id: str
    user_id: str
    time: datetime
    amount: int
    kind: str                 # P2P (to a person) or P2M (to a merchant)
    payee: str
    utr: str                  # 12-digit bank reference number
    state: str                # SUCCESS, DEBITED_NOT_CREDITED, NOT_DEBITED or REVERSED
    reversed_on: date | None
    compensation_paid: bool
    refund_state: str         # "", NOT_INITIATED, INITIATED or COMPLETED
    refund_on: date | None

    @property
    def day(self) -> date:
        return self.time.date()


@dataclass
class Match:
    """The result of looking for the payment a customer is talking about."""
    status: str               # found, several or none
    payments: list[Payment]
    note: str = ""            # says so when a detail the customer gave did not match


@dataclass(frozen=True)
class Decision:
    """What the rules say about one problem. Worked out by code, never by the AI model."""
    kind: str                 # which rule applied, e.g. failed_overdue
    action: str
    policy_ids: tuple[str, ...]
    payments: tuple[Payment, ...]
    deadline: date | None = None      # last day for the automatic reversal
    days_late: int = 0
    compensation: int = 0
    check_again_on: date | None = None
    report_by: date | None = None     # fraud: last safe day to report it
    most_compensation: int = 0        # fraud: the most RBI's small-fraud compensation could be


@dataclass
class Step:
    """One line in the "How it decided" panel."""
    title: str
    detail: str = ""


@dataclass
class Answer:
    action: str
    reply: str
    payments: list[Payment] = field(default_factory=list)
    policy_ids: list[str] = field(default_factory=list)
    deadline: date | None = None
    compensation: int = 0
    check_again_on: date | None = None
    report_by: date | None = None
    kind: str = ""            # which rule applied (see Decision.kind)
    steps: list[Step] = field(default_factory=list)
    answered_by: str = "basic"
    notice: str = ""          # set when the AI was not available and basic mode answered instead
    ai_calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    seconds: float = 0.0
