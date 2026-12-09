"""Answer grading for the golden set (eval/questions.yaml). Pure functions, no API calls.

A question can require:
- facts: words that must appear (accents and case ignored, matched at the start of a word). An item that is a
  list means "any of these".
- numbers: values that must appear in the answer within a tolerance, e.g. {value: 74.2, tol: 0.05}.
  Numbers are read in Brazilian or English format ("8.389" = 8389, "74,2%" = 74.2) and dates are ignored.
- out_of_scope: the answer must say explicitly that it did not find the information, and must not
  bring a money amount.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

DATE = re.compile(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b|\b\d{4}-\d{2}-\d{2}\b")
NUMBER = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?")
REFUSAL = (
    "nao encontrei", "nao encontramos", "nao tenho", "nao ha informac", "nao ha dados", "nao esta disponivel",
    "nao estao disponiveis", "nao consta", "fora do escopo", "nao possuo",
)
MONEY = re.compile(r"r\$\s*\d|\d[\d.,]*\s*(?:mil|milhoes|milhao|bilhoes|bilhao|mi|bi)\b(?!\w)")


def normalize(text: str) -> str:
    """Lowercase, no accents, regular spaces."""
    text = unicodedata.normalize("NFKD", str(text).lower())
    return "".join(c for c in text if not unicodedata.combining(c)).replace(" ", " ")


def parse_number(token: str) -> float:
    if "," in token:  # Brazilian: 8.389,5 or 74,2
        return float(token.replace(".", "").replace(",", "."))
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", token):  # 8.389 is a thousands separator
        return float(token.replace(".", ""))
    return float(token)


def extract_numbers(text: str) -> list[float]:
    """Every number in the text, with dates removed first so 06/04/2026 does not count as 6, 4 and 2026."""
    return [parse_number(t) for t in NUMBER.findall(DATE.sub(" ", str(text)))]


def has_fact(text: str, fact: str | list[str]) -> bool:
    options = fact if isinstance(fact, list) else [fact]
    norm = normalize(text)
    return any(re.search(r"(?<!\w)" + re.escape(normalize(o)), norm) for o in options)


def has_number(text: str, value: float, tol: float = 0.0) -> bool:
    return any(abs(n - value) <= tol + 1e-9 for n in extract_numbers(text))


def is_refusal(text: str) -> bool:
    norm = normalize(text)
    return any(p in norm for p in REFUSAL) and not MONEY.search(norm)


@dataclass
class Score:
    ok: bool
    failures: list[str] = field(default_factory=list)


def score_answer(answer: str, question: dict) -> Score:
    failures = []
    for fact in question.get("facts", []):
        if not has_fact(answer, fact):
            failures.append(f"falta o fato {fact!r}")
    for item in question.get("numbers", []):
        if not has_number(answer, item["value"], item.get("tol", 0.0)):
            failures.append(f"falta o número {item['value']} (±{item.get('tol', 0)})")
    if question.get("out_of_scope") and not is_refusal(answer):
        failures.append("não declarou que a informação está fora do escopo (ou trouxe um valor)")
    return Score(ok=not failures, failures=failures)
