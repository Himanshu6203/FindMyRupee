"""Small helpers for showing and reading rupee amounts, dates and Hinglish."""
from __future__ import annotations

import re
from datetime import date

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_MONTH = "(" + "|".join(MONTHS) + r")[a-z]*"

# Common Hindi words written in English letters. Words that are also English ("the", "to", "me") are left out.
HINDI_WORDS = set("""hai hain nahi nahin kya mera meri mere mujhe mujhse ko ka ki ke se paisa paise kab kaise kitna kitne
kitni gaya gaye gayi raha rahe rahi bhai karo kare karun wapas aaya aaye aayenge tha thi hua hue hui abhi tak kal aaj ne
aur lekin par bhi khaate khate galti galat bheja bheje bhej diya diye kisi kaun jaye chala chale dukaan dekho batao bata
ho gaya chahiye milega milenge matlab hota pehle baar wala wale rupaye hazaar""".split())


def rupees(amount: int) -> str:
    """Indian digit grouping: 96500 becomes ₹96,500 and 123456 becomes ₹1,23,456."""
    digits = str(amount)
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return "₹" + ",".join(groups + [tail])


def day(d: date) -> str:
    return f"{d.day} {d:%B} {d.year}"


def short_day(d: date) -> str:
    return f"{d.day} {d:%B}"


def is_hinglish(text: str) -> bool:
    words = re.findall(r"[a-z]+", text.lower())
    hits = sum(w in HINDI_WORDS for w in words)
    return hits >= 2 and hits / len(words) >= 0.15


def amounts_in(text: str) -> set[int]:
    """Every rupee amount that is written with a ₹, Rs or INR sign."""
    found = re.findall(r"(?:₹|\brs\.?|\binr)\s*(\d[\d,]*)", text, re.I)
    found += re.findall(r"(\d[\d,]*)\s*(?:rupees|rupaye|rupee)\b", text, re.I)
    return {int(n.replace(",", "")) for n in found if n.strip(",")}


def days_in(text: str) -> set[tuple[int, int]]:
    """Every date in the text as (day, month). Years are ignored."""
    low = text.lower()
    found = {(int(d), MONTHS.index(m) + 1) for d, m in re.findall(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH}\b", low)}
    found |= {(int(d), MONTHS.index(m) + 1) for m, d in re.findall(rf"\b{_MONTH}\s+(\d{{1,2}})(?:st|nd|rd|th)?\b", low)}
    return found
