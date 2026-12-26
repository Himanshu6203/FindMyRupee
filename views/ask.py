"""The chat page: ask about a payment and see where the money is."""
from __future__ import annotations

import re

import streamlit as st

from evals.metrics import cost_in_rupees, load_queries
from findmyrupee.config import MODEL
from findmyrupee.service import LABELS, Service
from views import pieces

AI_ANSWERS_PER_VISIT = 20      # protects the free daily limit of a public demo
LONGEST_WAIT = 20              # seconds before basic mode answers instead
YES = re.compile(r"\s*(?:yes|yeah|yep|ok|okay|sure|please|go ahead|do it|raise it|haan?|ha ji|haan ji|kar do|kardo|kar dijiye)(?:[\s,.!]+(?:please|pls|plz|do it|raise it|kar do|kardo|ji))?[\s.!]*", re.I)


@st.cache_resource
def get_service() -> Service:
    service = Service()
    if service.llm:
        service.llm.max_wait = LONGEST_WAIT
    return service


@st.cache_data
def examples(user_id: str) -> list[str]:
    """Up to three test queries for this customer that lead to different actions."""
    chosen = {}
    for q in load_queries():
        if q["user_id"] == user_id and len(q["query"]) <= 120:
            chosen.setdefault(q["expected_action"], q["query"])
    order = ["RAISE_TICKET", "ESCALATE_HUMAN", "WAIT", "CLARIFY", "EXPLAIN", "REFUSE"]
    return [chosen[a] for a in order if a in chosen][:3]


def start_over() -> None:
    st.session_state.turns = []


def ask(message: str) -> None:
    """Gets an answer and adds both sides to the conversation."""
    state, service = st.session_state, get_service()
    last = state.turns[-1] if state.turns else None
    if last and last["answer"].action == "RAISE_TICKET" and not last["ticket"] and YES.fullmatch(message):
        last["said_yes"] = message          # typing "yes" does the same as pressing the button
        raise_ticket(last)
        return
    kind = state.get("agent_kind", "basic")
    history = [(role, text) for t in state.turns for role, text in (("customer", t["message"]), ("agent", t["answer"].reply))]
    used_up = kind != "basic" and state.get("ai_answers", 0) >= AI_ANSWERS_PER_VISIT
    with st.spinner("Finding the payment"):
        answer = service.answer("basic" if used_up else kind, state.user_id, message, history[-6:])
    if used_up:
        answer.notice = f"This demo gives {AI_ANSWERS_PER_VISIT} AI answers per visit, so basic mode answered this one."
    if answer.ai_calls:
        state.ai_answers = state.get("ai_answers", 0) + 1
    state.turns.append(dict(message=message, answer=answer, ticket=None, said_yes=""))


def raise_ticket(turn: dict) -> None:
    st.session_state.ticket_count = st.session_state.get("ticket_count", 1000) + 1
    turn["ticket"] = f"FMR-{st.session_state.ticket_count}"


def page() -> None:
    state, service = st.session_state, get_service()
    state.setdefault("turns", [])
    customers = service.store.customers

    st.html('<div class="fmr hero"><h1>Where’s my money?</h1><p>Ask about a stuck, wrong or fraudulent UPI payment. FindMyRupee finds it, shows where '
            'the money is and tells you what happens next. This is a student demo with simulated payments, and today is always 12 January 2027.</p></div>')

    with st.container(horizontal=True, vertical_alignment="bottom", key="controls"):
        st.selectbox("View the demo as", list(customers), key="user_id", format_func=lambda i: customers[i].name, on_change=start_over, width=230)
        kinds = ["tools", "one_prompt", "basic"] if service.llm else ["basic"]
        st.selectbox("Answer with", kinds, key="agent_kind", format_func=LABELS.get, width=230, disabled=not service.llm)
        st.button("Start over", on_click=start_over, disabled=not state.turns)
    if not service.llm:
        st.caption("Running without an AI key, so answers come from keyword rules. Add a Gemini key to switch on the AI agent.")

    customer = customers[state.user_id]
    talk, case = st.columns([1.1, 1], gap="large")

    with talk:
        for i, turn in enumerate(state.turns):
            st.html(pieces.bubble("customer", turn["message"]))
            st.html(pieces.bubble("agent", turn["answer"].reply))
            if turn["answer"].notice:
                st.caption(turn["answer"].notice)
            if turn["said_yes"]:
                st.html(pieces.bubble("customer", turn["said_yes"]))
            if turn["ticket"]:
                st.html(pieces.bubble("agent", f"Ticket {turn['ticket']} is raised. You don't need to explain this again: the team has the payment details and what you wrote."))
            elif turn["answer"].action == "RAISE_TICKET" and i == len(state.turns) - 1:
                st.button("Raise this ticket", type="primary", key=f"ticket{i}", on_click=raise_ticket, args=(turn,))
        if not state.turns:
            st.html('<p class="fmr quiet">Type a problem in English or Hinglish, or try one of these:</p>')
            for i, text in enumerate(examples(state.user_id)):
                st.button(text, key=f"example{i}", on_click=ask, args=(text,), wrap=True)
        typed = st.chat_input("What went wrong with your payment?", max_chars=500)
        if typed:
            ask(typed)
            st.rerun()
        st.caption("This is a demo. Please don't type real payment or bank details.")

    with case:
        if state.turns:
            turn = state.turns[-1]
            answer = turn["answer"]
            with st.container(key="case"):
                fresh = state.get("last_seen") != len(state.turns)
                state.last_seen = len(state.turns)
                st.html(f'<div class="fmr case"><h2>{pieces.escape(pieces.headline(answer))}</h2>{pieces.trail(answer, fresh)}{pieces.facts(answer)}'
                        f'{pieces.next_step(answer)}{pieces.rules(answer, service.notes)}</div>')
                if answer.action in ("RAISE_TICKET", "ESCALATE_HUMAN"):
                    with st.expander("Note for the support team"):
                        st.html(f'<div class="fmr note">{pieces.escape(pieces.team_note(answer, customer, turn["message"]))}</div>')
                with st.expander("How it decided"):
                    cost = cost_in_rupees(dict(model=MODEL, tokens_in=answer.tokens_in, tokens_out=answer.tokens_out))
                    st.html(pieces.how_it_decided(answer, cost))
            with st.expander(f"{customer.name.split()[0]}’s payments"):
                st.html(pieces.passbook(customer))
        else:
            st.html(pieces.passbook(customer))
