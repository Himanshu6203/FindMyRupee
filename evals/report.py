"""Writes the latest scores into README.md. Run it after an evaluation:  python -m evals.report"""
from __future__ import annotations

import sys

from evals.metrics import interval, load_queries, summary
from findmyrupee.config import ROOT
from findmyrupee.service import LABELS

START, END = "<!-- results:start -->", "<!-- results:end -->"


def table() -> str:
    lines = ["| Version | Fully right, real-world (100) | Fully right, own queries (71) | Right action | Safe answers | Typical time | Cost per answer |", "|---|---|---|---|---|---|---|"]
    for kind in ("tools", "one_prompt", "basic"):
        real, own, both = (summary(kind, load_queries(s)) for s in (["real_world"], ["test"], ["real_world", "test"]))
        if not both:
            lines.append(f"| {LABELS[kind]} | Not tested yet | Not tested yet | – | – | – | – |")
            continue
        cells = [_share(s["full"]) if s else "Not tested yet" for s in (real, own)]
        partly = "" if both["answered"] == both["asked"] else f" ({both['answered']} of {both['asked']} queries so far)"
        lines.append(f"| {LABELS[kind]}{partly} | {cells[0]} | {cells[1]} | {both['action'][0]} of {both['action'][1]} | {both['safe'][0]} of {both['safe'][1]} | "
                     + (f"{both['typical_seconds']:.1f} s | {price(both['rupees'])} |" if both["ai_calls"] else "Instant | Free |"))
    return "\n".join(lines)


def price(rupees: float | None) -> str:
    return "Unknown" if rupees is None else f"₹{rupees:.2f}"


def _share(pair) -> str:
    right, total = pair
    low, high = interval(right, total)
    return f"**{right / total:.0%}** (likely {low:.0%} to {high:.0%})"


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    path = ROOT / "README.md"
    text = path.read_text(encoding="utf-8")
    before, rest = text.split(START)
    _, after = rest.split(END)
    path.write_text(f"{before}{START}\n{table()}\n{END}{after}", encoding="utf-8")
    print(table())


if __name__ == "__main__":
    main()
