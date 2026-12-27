"""All settings in one place. The Gemini ones can be changed in a .env file."""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DATA = ROOT / "data"
NOTES = ROOT / "knowledge_base"
RESULTS = ROOT / "evals" / "results"

# The payments are simulated, so "today" is fixed. That way the correct answers never change.
NOW = datetime(2027, 1, 12, 12, 0)

# RBI rules for failed payments (see knowledge_base/01 and 02)
REVERSAL_DAYS = {"P2P": 1, "P2M": 5}
COMPENSATION_PER_DAY = 100

# RBI rules for fraud on payments from 1 January 2027 (see knowledge_base/10)
FRAUD_REPORT_DAYS = 5
SMALL_FRAUD_PERCENT, SMALL_FRAUD_CAP, SMALL_FRAUD_MAX_LOSS = 85, 25_000, 50_000

# Our own product decisions, not official rules (see knowledge_base/05 and 12)
HIGH_VALUE = 10_000
REFUND_WAIT_DAYS = 7

# Gemini. Flash-Lite is the default because its free daily limit is much higher than Flash's.
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
REQUESTS_PER_MINUTE = int(os.getenv("GEMINI_REQUESTS_PER_MINUTE", "10"))
MAX_STEPS = 6

# US dollars per 1 million tokens (input, output), from Google's pricing page on 26 December 2026.
# Gemini 3.8 Flash uses the price that starts on 1 January 2027.
PRICES = {"gemini-3.5-flash-lite": (0.30, 2.50), "gemini-3.8-flash": (1.50, 7.50)}
USD_TO_INR = 92.4  # approximate rate, late December 2026


def gemini_key() -> str:
    return os.getenv("GEMINI_API_KEY", "").strip()
