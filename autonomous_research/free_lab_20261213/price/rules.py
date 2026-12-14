"""Diagnostic policies locked before inspecting new task-level outcomes.

Inputs are only names, visible prices and task text. No model or reference choice.
"""
from __future__ import annotations

import html
import re
from typing import NamedTuple

STOP = frozenset("""find the cheapest lowest offer offers for if multiple share price return all
of them a an or and at in of best that which have has on from this their is be would are
like please need to under as it with can only I me my matching match price same""".lower().split())


class Item(NamedTuple):
    url: str
    title: str
    cents: int | None


def terms(text: str) -> set[str]:
    normalized = html.unescape(text).casefold()
    normalized = re.sub(r"</?task>", "", normalized)
    return set(re.findall(r"[a-z]+|\d+", normalized)) - STOP


def cheapest(items):
    if not items:
        return []
    price = min(item.cents for item in items)
    return sorted({item.url for item in items if item.cents == price})


def decisions(request, products):
    all_prices = [item for item in products if item.cents is not None]
    positive = [item for item in all_prices if item.cents > 0]
    wanted = terms(request)
    hits = [(len(wanted & terms(item.title)), item) for item in positive]
    overlap = max([count for count, _ in hits], default=0)
    best = [item for count, item in hits if count == overlap and count > 0]
    return {"raw_min": cheapest(all_prices), "positive_min": cheapest(positive),
            "overlap_min": cheapest(best)}
