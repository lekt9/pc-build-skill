"""Title matching and spec fields read off a product name."""

from __future__ import annotations

import re

QUALIFIERS = {"ti", "xt", "super"}


def tokens(text: str) -> list[str]:
    raw = re.sub(r"[^a-z0-9]+", " ", text.casefold()).split()
    out: list[str] = []
    for token in raw:
        if token == "x3d" and out and out[-1][-1].isdigit():
            out[-1] = out[-1] + "x3d"
        else:
            out.append(token)
    return out


def significant(text: str) -> list[str]:
    return [t for t in tokens(text) if len(t) >= 2 or t.isdigit()]


def title_matches(title: str, query: str) -> bool:
    """True when the title is that query, not a taller sku (5070 Ti, 9070 XT)."""
    want = significant(query)
    have = significant(title)
    if not want or not have:
        return False
    have_set = set(have)
    if not all(token in have_set for token in want):
        return False
    extra = (have_set & QUALIFIERS) - set(want)
    shares_model = any(any(ch.isdigit() for ch in token) for token in want)
    if extra and shares_model:
        return False
    return True


def ram_gb(title: str) -> int | None:
    match = re.search(r"(\d+)\s*GB\b", title, re.I)
    return int(match.group(1)) if match else None


def ram_speed(title: str) -> int | None:
    match = re.search(r"(?:DDR\s*[45]|PC)\s*-?\s*(\d{4})", title, re.I)
    return int(match.group(1)) if match else None


def ram_cl(title: str) -> int | None:
    match = re.search(r"\bCL\s*(\d{2})\b", title, re.I)
    return int(match.group(1)) if match else None


def is_ddr5(title: str) -> bool:
    if re.search(r"DDR\s*4\b", title, re.I):
        return False
    if re.search(r"DDR\s*5\b", title, re.I):
        return True
    speed = ram_speed(title)
    return speed is not None and speed >= 4800


def ssd_gb(title: str) -> int | None:
    tb = re.search(r"(\d+(?:\.\d+)?)\s*TB\b", title, re.I)
    if tb:
        return int(float(tb.group(1)) * 1000)
    gb = re.search(r"(\d+)\s*GB\b", title, re.I)
    return int(gb.group(1)) if gb else None


def psu_watts(title: str) -> int | None:
    match = re.search(r"(\d{3,4})\s*W\b", title, re.I)
    return int(match.group(1)) if match else None


def parse_price(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        return number if number > 0 else None
    text = str(value).strip()
    if not text or text.casefold() == "ask":
        return None
    text = text.replace("S$", "").replace("SGD", "").replace("$", "").replace(",", "")
    text = text.strip()
    match = re.search(r"\d+(?:\.\d+)?", text)
    if not match:
        return None
    number = float(match.group(0))
    return number if number > 0 else None
