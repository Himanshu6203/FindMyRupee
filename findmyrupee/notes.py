"""Loads the policy notes and finds the right ones for a question (keyword search, BM25 ranking)."""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from .config import NOTES

STOPWORDS = set("a an and any are as at be been but by can did do does for from get got has have how i if in is it its long many me my "
                "not of on or our out should so than that the them then there they this to was we what when where which who why "
                "will with you your ho hai hain ka ki ke ko se me mein kya to".split())

# Everyday English and Hinglish words mapped to the words used in the notes
GLOSSARY = {
    "paisa": "money", "paise": "money", "rupaye": "money", "wapas": "return refund", "waapas": "return refund", "vapas": "return refund",
    "galat": "wrong", "galti": "wrong mistake", "dukaan": "merchant", "dukan": "merchant", "shop": "merchant", "shopkeeper": "merchant",
    "store": "merchant", "seller": "merchant", "friend": "person", "aadmi": "person", "kitne": "days", "din": "days", "late": "delay",
    "extra": "compensation", "penalty": "compensation", "harjana": "compensation", "shikayat": "complaint", "complain": "complaint",
    "scam": "fraud", "scammed": "fraud", "cheated": "fraud", "dhokha": "fraud", "thag": "fraud", "stuck": "failed", "atka": "failed",
    "atakne": "failed", "atke": "failed", "fail": "failed", "reverse": "reversed", "undo": "reversed", "chargeback": "request receiver",
    "twice": "duplicate", "stranger": "stranger mistake", "charge": "free", "cost": "free", "fee": "free", "holiday": "calendar",
    "working": "calendar", "matlab": "mean", "pahle": "first", "pehle": "first", "sabse": "first",
}


# The same rule with different limits: for a person or a shop, and for payments before or after 1 January 2027.
# If a search finds one, it returns the other too, so that nobody applies the wrong limit.
PAIRS = {"KB01": "KB02", "KB02": "KB01", "KB09": "KB10", "KB10": "KB09"}


@dataclass(frozen=True)
class Note:
    id: str
    title: str
    source_type: str     # official, bank, secondary or project_assumption
    source_url: str
    body: str
    internal: bool       # notes for the agent itself, never shown to customers


def load_notes(folder=NOTES) -> dict[str, Note]:
    notes = {}
    for path in sorted(folder.glob("*.md")):
        _, header, body = path.read_text(encoding="utf-8").split("---\n", 2)
        meta = dict(line.split(": ", 1) for line in header.strip().splitlines() if ": " in line)
        meta = {k: v.strip().strip('"') for k, v in meta.items()}
        body = body.strip().split("\n", 1)[1].strip()      # the first line repeats the title
        notes[meta["id"]] = Note(meta["id"], meta["title"], meta["source_type"], meta.get("source_url", ""), body,
                                 meta.get("audience") == "internal")
    return notes


def _words(text: str) -> list[str]:
    words = []
    for w in re.findall(r"t\+\d|[a-z0-9]+", text.lower()):
        for part in GLOSSARY.get(w, GLOSSARY.get(w.rstrip("s"), w)).split():
            if part not in STOPWORDS:
                words.append(_stem(part))
    return words


def _stem(word: str) -> str:
    """Cuts common endings, so that "fails", "failed" and "failing" count as the same word."""
    for ending in ("ing", "ed", "es", "s", "e"):
        if word.endswith(ending) and not word.endswith("ss") and len(word) - len(ending) >= 3:
            return word[:-len(ending)]
    return word


class NoteSearch:
    """BM25: a note scores higher when it contains the question's rarer words, without rewarding sheer length."""

    def __init__(self, notes: dict[str, Note]):
        self.notes = {i: n for i, n in notes.items() if not n.internal}
        self.counts = {i: Counter(_words(f"{n.title} {n.title} {n.title} {n.body}")) for i, n in self.notes.items()}
        self.average = sum(sum(c.values()) for c in self.counts.values()) / len(self.counts)
        self.in_notes = Counter(w for c in self.counts.values() for w in c)

    def search(self, question: str, limit: int = 3) -> list[Note]:
        k, b, total = 1.5, 0.75, len(self.notes)
        scores = {}
        for i, count in self.counts.items():
            length = sum(count.values()) / self.average
            score = 0.0
            for w in set(_words(question)):
                if w in count:
                    rarity = math.log(1 + (total - self.in_notes[w] + 0.5) / (self.in_notes[w] + 0.5))
                    score += rarity * count[w] * (k + 1) / (count[w] + k * (1 - b + b * length))
            if score > 0:
                scores[i] = score
        best = sorted(scores, key=scores.get, reverse=True)[:limit]
        best += [PAIRS[i] for i in best if i in PAIRS and PAIRS[i] not in best]
        return [self.notes[i] for i in dict.fromkeys(best)]
