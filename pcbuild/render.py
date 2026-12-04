"""Markdown and JSON for price, research, and build results."""

from __future__ import annotations

import json
from typing import Any

from pcbuild.models import BuildLine, BuildResult, Offer, Post, Timing
from pcbuild.engine import Execution


def money(value: float | None) -> str:
    if value is None:
        return ""
    if abs(value - round(value)) < 0.001:
        return f"{int(round(value)):,}"
    return f"{value:,.2f}"


def render_build(result: BuildResult, as_json: bool = False) -> str:
    if as_json:
        return json.dumps(_build_json(result), indent=2) + "\n"
    lines: list[str] = []
    if result.example_label:
        lines.append(f"# {result.example_label}")
        lines.append("")
        if result.example_note:
            lines.append(result.example_note)
            lines.append("")
    lines.append(f"# {result.profile_label}")
    lines.append("")
    lines.append(f"Budget S${money(result.budget)}. Prices in SGD. Case and cooler are omitted.")
    lines.append("")
    lines.append("| Part | Pick | Price (S$) | Source | New/used |")
    lines.append("| --- | --- | ---: | --- | --- |")
    for line in result.lines:
        lines.append(
            "| {part} | {pick} | {price} | {source} | {condition} |".format(
                part=_cell(line.part),
                pick=_cell(line.pick),
                price=money(line.price),
                source=_cell(line.source),
                condition=_cell(line.condition),
            )
        )
    if not result.lines:
        lines.append("| — | No part met the profile |  |  |  |")
    lines.append("")
    lines.extend(_total_lines(result))
    lines.append("")
    notes = [line for line in result.lines if line.note]
    if notes:
        lines.append("## Line notes")
        lines.append("")
        for line in notes:
            extra = ""
            if line.list_date and line.list_date not in line.note:
                extra = f" List date {line.list_date}."
            lines.append(f"- {line.part}: {line.note}.{extra}")
        lines.append("")
    alt = _alternative_lines(result.alternatives)
    if alt:
        lines.append("## Also seen")
        lines.append("")
        lines.extend(alt)
        lines.append("")
    if result.posts:
        lines.append("## Reddit")
        lines.append("")
        for post in result.posts[:8]:
            score = f" ({post.score})" if post.score is not None else ""
            lines.append(f"- {post.title}{score}")
            if post.url:
                lines.append(f"  {post.url}")
        lines.append("")
    if result.caveats:
        lines.append("## Caveats")
        lines.append("")
        for note in result.caveats:
            lines.append(f"- {note}")
        lines.append("")
    if result.warnings:
        lines.append("## Warnings")
        lines.append("")
        for note in result.warnings:
            lines.append(f"- {note}")
        lines.append("")
    lines.extend(_timing_lines(result.timings, result.route_pages))
    return "\n".join(lines).rstrip() + "\n"


def render_price(execution: Execution, query: str, as_json: bool = False) -> str:
    if as_json:
        payload = {
            "query": query,
            "offers": [_offer_json(offer) for offer in execution.offers],
            "timings": [timing.as_dict() for timing in execution.timings],
            "warnings": execution.warnings,
            "route_pages": execution.route_pages,
        }
        return json.dumps(payload, indent=2) + "\n"
    lines = [f"# Prices for {query}", ""]
    if execution.offers:
        lines.append("| Category | Pick | Price (S$) | Source | New/used |")
        lines.append("| --- | --- | ---: | --- | --- |")
        for offer in sorted(execution.offers, key=lambda item: (item.category, item.price or 0)):
            if offer.price is None:
                continue
            lines.append(
                f"| {_cell(offer.category)} | {_cell(offer.title)} | {money(offer.price)} | "
                f"{_cell(offer.source)} | {_cell(offer.condition)} |"
            )
        lines.append("")
    else:
        lines.append("No priced offers.")
        lines.append("")
    uncertain = [offer for offer in execution.offers if offer.note]
    if uncertain:
        lines.append("## Notes")
        lines.append("")
        for offer in uncertain:
            if offer.price is None and offer.ambiguous:
                lines.append(f"- {offer.source} / {offer.title}: {offer.note}")
            elif offer.uncertain:
                lines.append(f"- {offer.source} / {offer.title}: {offer.note}")
        lines.append("")
    if execution.warnings:
        lines.append("## Warnings")
        lines.append("")
        for note in execution.warnings:
            lines.append(f"- {note}")
        lines.append("")
    lines.extend(_timing_lines(execution.timings, execution.route_pages))
    return "\n".join(lines).rstrip() + "\n"


def render_research(execution: Execution, query: str, as_json: bool = False) -> str:
    if as_json:
        payload = {
            "query": query,
            "posts": [_post_json(post) for post in execution.posts],
            "titles_only": bool(execution.posts) and all(post.titles_only for post in execution.posts),
            "timings": [timing.as_dict() for timing in execution.timings],
            "warnings": execution.warnings,
            "route_pages": execution.route_pages,
        }
        return json.dumps(payload, indent=2) + "\n"
    lines = [f"# Reddit: {query}", ""]
    if execution.posts and all(post.titles_only for post in execution.posts):
        lines.append("Titles only. These are signals about the discussion, not the thread bodies.")
        lines.append("")
    if not execution.posts:
        lines.append("No matching titles.")
        lines.append("")
    for post in execution.posts:
        score = f" ({post.score})" if post.score is not None else ""
        lines.append(f"- {post.title}{score}")
        if post.url:
            lines.append(f"  {post.url}")
        if post.excerpt:
            lines.append(f"  {post.excerpt}")
    lines.append("")
    if execution.warnings:
        lines.append("## Warnings")
        lines.append("")
        for note in execution.warnings:
            lines.append(f"- {note}")
        lines.append("")
    lines.extend(_timing_lines(execution.timings, execution.route_pages))
    return "\n".join(lines).rstrip() + "\n"


def render_learn(execution: Execution, as_json: bool = False) -> str:
    if as_json:
        return json.dumps(
            {
                "learned": execution.learned,
                "timings": [timing.as_dict() for timing in execution.timings],
                "warnings": execution.warnings,
            },
            indent=2,
        ) + "\n"
    lines = ["# Learn", "", "Sites were requested one at a time.", ""]
    lines.extend(_timing_lines(execution.timings, 0))
    if execution.warnings:
        lines.append("## Warnings")
        lines.append("")
        for note in execution.warnings:
            lines.append(f"- {note}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _total_lines(result: BuildResult) -> list[str]:
    totals = result.totals
    shown = totals.get("shown") or 0
    budget = float(totals.get("budget") or result.budget)
    lines = [f"Table total: S${money(shown)}."]
    used = totals.get("used_gpu")
    new = totals.get("new_gpu")
    if isinstance(used, (int, float)):
        lines.append(
            f"Total with the cheapest used GPU{_gpu_label(result, 'used')}: "
            f"S${money(used)}.{_budget_clause(used, budget)}"
        )
    if isinstance(new, (int, float)):
        lines.append(
            f"Total with the cheapest new GPU{_gpu_label(result, 'new')}: "
            f"S${money(new)}.{_budget_clause(new, budget)}"
        )
    return lines


def _gpu_label(result: BuildResult, condition: str) -> str:
    chosen = [line for line in result.lines if line.part == "GPU" and line.condition == condition]
    alts = [
        offer
        for offer in result.alternatives.get("gpu", [])
        if offer.condition == condition and offer.price is not None
    ]
    pool = list(chosen) + list(alts)
    if not pool:
        return ""
    best = min(pool, key=lambda item: item.price)
    title = best.pick if isinstance(best, BuildLine) else best.title
    return f" ({title}, {best.source})"


def _budget_clause(total: float, budget: float) -> str:
    gap = round(total - budget, 2)
    if gap > 0:
        return f" S${money(gap)} over the S${money(budget)} budget."
    return f" Within the S${money(budget)} budget."


def _alternative_lines(alternatives: dict[str, list[Offer]]) -> list[str]:
    lines: list[str] = []
    for part, offers in alternatives.items():
        priced = [offer for offer in offers if offer.price is not None]
        if not priced:
            continue
        lines.append(f"### {part}")
        lines.append("")
        for offer in priced:
            flag = " Confirm before using this figure." if offer.uncertain else ""
            lines.append(
                f"- {offer.title} — S${money(offer.price)} — {offer.source} — {offer.condition}.{flag}"
            )
        lines.append("")
    return lines


def _timing_lines(timings: list[Timing], route_pages: int) -> list[str]:
    if not timings and not route_pages:
        return []
    lines = ["## Timings", ""]
    if route_pages:
        lines.append(
            f"Shop and Reddit searches are `unbrowse_do` pages batches "
            f"({route_pages} URL{'s' if route_pages != 1 else ''} this run, at most 100 side by side per call). "
            "A cold site is its own call before that site joins a batch. PDF lists are separate calls."
        )
        lines.append("")
    recorded = [timing for timing in timings if timing.recorded and timing.ms is not None and timing.phase != "learn"]
    if recorded:
        slowest = max(timing.ms or 0 for timing in recorded if timing.phase == "routes") if any(
            timing.phase == "routes" for timing in recorded
        ) else None
        lines.append(
            "Recorded per-call milliseconds from the example snapshot. "
            "They are the working skill's observed warm-route times, shown here so the shape is visible. "
            "This process did not measure a live node."
        )
        if slowest:
            lines.append(
                f"Side by side, the batch waits on the slowest page (about {slowest:,} ms in this snapshot), not the sum."
            )
        lines.append("")
    lines.append("| Phase | Site | How | ms |")
    lines.append("| --- | --- | --- | ---: |")
    for timing in timings:
        ms = "" if timing.ms is None else f"{timing.ms:,}"
        lines.append(f"| {_cell(timing.phase)} | {_cell(timing.site)} | {_cell(timing.how)} | {ms} |")
    lines.append("")
    return lines


def _build_json(result: BuildResult) -> dict[str, Any]:
    return {
        "example_label": result.example_label,
        "example_note": result.example_note,
        "profile": result.profile,
        "profile_label": result.profile_label,
        "budget_sgd": result.budget,
        "currency": "SGD",
        "lines": [
            {
                "part": line.part,
                "pick": line.pick,
                "price": line.price,
                "source": line.source,
                "condition": line.condition,
                "url": line.url,
                "uncertain": line.uncertain,
                "note": line.note,
                "list_date": line.list_date,
            }
            for line in result.lines
        ],
        "alternatives": {
            part: [_offer_json(offer) for offer in offers]
            for part, offers in result.alternatives.items()
            if offers
        },
        "totals": result.totals,
        "posts": [_post_json(post) for post in result.posts],
        "caveats": result.caveats,
        "warnings": result.warnings,
        "timings": [timing.as_dict() for timing in result.timings],
        "route_pages": result.route_pages,
    }


def _offer_json(offer: Offer) -> dict[str, Any]:
    return {
        "category": offer.category,
        "title": offer.title,
        "price": offer.price,
        "source": offer.source,
        "condition": offer.condition,
        "url": offer.url,
        "uncertain": offer.uncertain,
        "ambiguous": offer.ambiguous,
        "note": offer.note,
        "list_date": offer.list_date,
    }


def _post_json(post: Post) -> dict[str, Any]:
    return {
        "title": post.title,
        "url": post.url,
        "score": post.score,
        "excerpt": post.excerpt,
        "titles_only": post.titles_only,
        "subreddit": post.subreddit,
    }


def _cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")
