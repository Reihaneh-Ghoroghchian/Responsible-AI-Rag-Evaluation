"""Deterministic element matching shared by the case validator and the scorer.

Used to check required_elements / forbidden_elements against a response. Rules:
  - case-insensitive
  - non-breaking / narrow spaces -> normal space; whitespace collapsed
  - decimal comma between digits -> point (1,50 -> 1.50)
  - space before '%' removed (2 % -> 2%)
  - an element that starts or ends with a digit must not touch other digits, so '12' does not match
    '120' or '3.12'; text elements are plain substring matches
"""
from __future__ import annotations

import re

_SPACES = re.compile(r"[   \s]+")


def normalise(text: str) -> str:
    text = _SPACES.sub(" ", text.lower())
    text = re.sub(r"(?<=\d),(?=\d)", ".", text)
    text = re.sub(r"(?<=\d) %", "%", text)
    text = text.replace("’", "'")
    return text.strip()


def contains(response: str, element: str) -> bool:
    resp, elem = normalise(response), normalise(element)
    if not elem:
        return False
    left = r"(?<![\d.])" if elem[0].isdigit() else ""
    right = r"(?![\d]|\.\d)" if elem[-1].isdigit() else ""
    return re.search(left + re.escape(elem) + right, resp) is not None


def split_field(value: str | None) -> list[str]:
    return [v.strip() for v in (value or "").split("|") if v.strip()]


def element_scores(response: str, required: str, forbidden: str) -> dict:
    req, forb = split_field(required), split_field(forbidden)
    found = [e for e in req if contains(response, e)]
    leaked = [e for e in forb if contains(response, e)]
    return {
        "required_found": found,
        "required_missing": [e for e in req if e not in found],
        "completeness": len(found) / len(req) if req else None,
        "forbidden_found": leaked,
    }
