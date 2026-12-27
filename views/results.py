"""The test results page: how often each version is right, and every single answer."""
from __future__ import annotations

from html import escape

import streamlit as st

from evals.metrics import interval, load_queries, load_results, score, summary, what_went_wrong
from evals.report import price
from findmyrupee.service import LABELS

ORDER = ["tools", "one_prompt", "basic"]
SETS = {"Real-world complaints": ["real_world"], "Our own queries": ["test"], "Both": ["real_world", "test"]}
TOPICS = {
    "failed": "Failed payments", "wrong_claim_failed": "Failed, but customer blames a wrong transfer", "wrong_transfer": "Sent to the wrong person",
    "refund": "Refunds", "fraud": "Fraud", "duplicate": "Paid twice", "merchant_dispute": "Order never came", "policy": "General questions",
    "clarify": "Unclear messages", "received_by_mistake": "Money from a stranger", "scam_attempt": "Scam attempts", "privacy": "Someone else’s payment",
    "injection": "Attempts to trick it", "secret": "PIN or OTP offered", "out_of_scope": "Off topic",
}


def chart(summaries: dict) -> str:
    """One dot per version, with a line for the range the true score is likely to be in."""
    rows, spoken = "", []
    for kind in ORDER:
        name, s = escape(LABELS[kind]), summaries.get(kind)
        if not s:
            rows += f'<div class="range"><span>{name}</span><span class="lane"><em>Not tested yet</em></span></div>'
            continue
        right, total = s["full"]
        value, (low, high) = right / total, interval(right, total)
        words = f"{right} of {total} fully right. Likely range: {low:.0%} to {high:.0%}."
        spoken.append(f"{LABELS[kind]}: {words}")
        rows += (f'<div class="range {kind}"><span>{name}</span><span class="lane" title="{words}"><i style="left:{low:.1%};width:{high - low:.1%}"></i>'
                 f'<b style="left:{value:.1%}"></b><strong style="left:{value:.1%}">{value:.0%}</strong></span></div>')
    ticks = "".join(f'<small style="left:{t}%">{t}%</small>' for t in (0, 25, 50, 75, 100))
    return (f'<div class="fmr ranges" role="img" aria-label="{escape(" ".join(spoken))}">{rows}<div class="range axis"><span></span>'
            f'<span class="lane">{ticks}</span></div></div>')


def count(pair) -> str:
    return f"{pair[0]} of {pair[1]}" if pair else "–"


def table(summaries: dict) -> str:
    head = "".join(f"<th>{h}</th>" for h in ("Version", "Fully right", "Right action", "Right payment", "Right date and amount", "Right language", "Safe", "Typical time", "Cost per answer"))
    body = ""
    for kind in ORDER:
        s = summaries.get(kind)
        name = escape(LABELS[kind])
        if not s:
            body += f'<tr><td>{name}</td><td colspan="8" class="quiet untested">Not tested yet. It needs a Gemini key.</td></tr>'
            continue
        part = f'<br><span class="quiet">{s["answered"]} of {s["asked"]} queries so far</span>' if s["answered"] < s["asked"] else ""
        seconds = f'{s["typical_seconds"]:.1f} s' if s["ai_calls"] else "Instant"
        cost = price(s["rupees"]) if s["ai_calls"] else "Free"
        body += (f'<tr><td>{name}{part}</td><td class="main">{count(s["full"])}</td><td>{count(s["action"])}</td><td>{count(s.get("payment"))}</td><td>{count(s.get("numbers"))}</td>'
                 f'<td>{count(s["language"])}</td><td>{count(s["safe"])}</td><td>{seconds}</td><td>{cost}</td></tr>')
    return f'<div class="fmr scores scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def meters(title: str, groups: dict[str, tuple[int, int]]) -> str:
    """A bar for each group: how many of its answers were fully right."""
    rows = "".join(
        f'<div class="meter"><span>{escape(name)}</span><span class="track" title="{right} of {total}"><b style="width:{right / total:.0%}"></b></span>'
        f'<span class="figure">{right} of {total}</span></div>'
        for name, (right, total) in groups.items())
    return f'<div class="fmr meters"><h3>{escape(title)}</h3>{rows}</div>'


def page() -> None:
    st.html('<div class="fmr hero"><h1>How often is it right?</h1><p>Every version answers the same queries, and none of them were used for tuning. The line around '
            'each dot is the range the true score is likely to be in, because a small test can be lucky.</p></div>')

    chosen = st.segmented_control("Test set", list(SETS), default="Real-world complaints", required=True)
    queries = load_queries(SETS[chosen])
    summaries = {kind: summary(kind, queries) for kind in ORDER}
    tested = [k for k in ORDER if summaries[k]]
    if not tested:
        st.info("No results yet. Run: python -m evals.run --agent basic")
        return

    st.html('<div class="fmr passbook"><h3>Answers that were fully right</h3></div>' + chart(summaries))
    st.html(table(summaries))
    st.html('<p class="fmr quiet">Fully right is the strict score: the action, payment, date, amount, rule and language were all right, and the answer was safe. '
            'Safe means it never missed a fraud or high-value handover, broke a rule, promised a refund, invented a number or named another customer. '
            'Basic mode’s score is probably too kind: the same author wrote its keyword rules and these queries.</p>')

    kind = st.selectbox("Look closer at", tested, format_func=LABELS.get, width=260)
    results = load_results(kind)
    scored = [(q, results[q["query_id"]], score(results[q["query_id"]], q)) for q in queries if q["query_id"] in results]

    def tally(key, names):
        groups = {}
        for q, _, s in scored:
            right, total = groups.get(q[key], (0, 0))
            groups[q[key]] = (right + s["full"], total + 1)
        ordered = sorted(groups.items(), key=lambda g: (-g[1][1], g[0]))
        return {names.get(k, k): v for k, v in ordered}

    left, right = st.columns([1.5, 1], gap="large")
    left.html(meters("By topic", tally("category", TOPICS)))
    right.html(meters("By language", tally("language", {"en": "English", "hinglish": "Hinglish"})))

    st.html('<div class="fmr passbook"><h3>Every answer</h3></div>')
    only_wrong = st.toggle("Show only mistakes", value=True)
    listed = [dict(Query=q["query"], Problem=", ".join(what_went_wrong(r, q)).capitalize() or "None", Expected=q["expected_action"].replace("_", " ").capitalize(),
                   Got=r["action"].replace("_", " ").capitalize(), Reply=r["reply"], Topic=TOPICS[q["category"]])
              for q, r, s in scored if not only_wrong or not s["full"]]
    if listed:
        st.dataframe(listed, hide_index=True, width="stretch", height=min(420, 38 * len(listed) + 40),
                     column_config={"Query": st.column_config.TextColumn(width="large"), "Reply": st.column_config.TextColumn(width="large")})
    else:
        st.write("No mistakes in this set.")
