"""Runs one version of the agent on the test queries and saves every answer.

  python -m evals.run --agent basic
  python -m evals.run --agent tools --split dev --limit 10

Finished queries are skipped, so if the free daily limit runs out, run the same command again the next day.
Tune prompts on the dev split only. Use test and real_world only to measure a finished version.
"""
from __future__ import annotations

import argparse
import json
import sys

from evals.metrics import interval, load_queries, load_results, reply_problems, summary, what_went_wrong
from findmyrupee import __version__
from findmyrupee.config import RESULTS
from findmyrupee.llm import AIUnavailable, DailyLimitReached
from findmyrupee.service import LABELS, Service


def main(argv=None, service: Service | None = None) -> int:
    parser = argparse.ArgumentParser(description="Test the agent on the labelled queries.")
    parser.add_argument("--agent", choices=list(LABELS), default="basic")
    parser.add_argument("--split", nargs="+", choices=["dev", "test", "real_world"], default=["dev", "test", "real_world"])
    parser.add_argument("--limit", type=int, help="stop after this many new queries")
    parser.add_argument("--fresh", action="store_true", help="answer these queries again, even if they are already saved")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    service = service or Service()
    queries, done = load_queries(args.split), load_results(args.agent)
    if args.fresh:
        done = {k: v for k, v in done.items() if k not in {q["query_id"] for q in queries}}
        _save(args.agent, done)
    todo = [q for q in queries if q["query_id"] not in done][: args.limit]
    print(f"FindMyRupee {__version__}, {LABELS[args.agent]}: {len(todo)} queries to answer now, {sum(q['query_id'] in done for q in queries)} already saved.")

    for i, q in enumerate(todo, 1):
        try:
            a = service.agent(args.agent, q["user_id"]).answer(q["query"])
        except DailyLimitReached:
            print("\nThe free daily limit is used up. Everything so far is saved. Run the same command again tomorrow.")
            break
        except AIUnavailable as problem:
            print(f"\nStopped: {problem}\nEverything so far is saved.")
            break
        done[q["query_id"]] = dict(
            query_id=q["query_id"], action=a.action, payment_ids=[p.id for p in a.payments], policy_ids=a.policy_ids,
            deadline=a.deadline.isoformat() if a.deadline else "", compensation=a.compensation, reply=a.reply,
            reply_problems=reply_problems(a, q, service), steps=[[s.title, s.detail] for s in a.steps], seconds=round(a.seconds, 3),
            ai_calls=a.ai_calls, tokens_in=a.tokens_in, tokens_out=a.tokens_out, model=service.llm.model if a.ai_calls else "", version=__version__)
        _save(args.agent, done)
        if args.agent != "basic":
            wrong = what_went_wrong(done[q["query_id"]], q)
            print(f"{i:>3}/{len(todo)} {'ok   ' if not wrong else 'CHECK'} {q['query_id']} {a.action:<15} {q['query'][:60]}{'   <- ' + ', '.join(wrong) if wrong else ''}")

    for split in args.split:
        s = summary(args.agent, load_queries([split]))
        if s:
            right, total = s["action"]
            low, high = interval(right, total)
            full, _ = s["full"]
            print(f"{split:<11} right action {right}/{total} = {right / total:.0%} (likely range {low:.0%} to {high:.0%}), fully right {full}/{total} = {full / total:.0%}")
    return 0


def _save(agent: str, rows: dict[str, dict]) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(rows[k], ensure_ascii=False) for k in sorted(rows)]
    (RESULTS / f"{agent}.jsonl").write_text("\n".join(lines) + "\n" if lines else "", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
