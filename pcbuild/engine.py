"""Learn one site at a time. Replay warm routes in one `pages` batch."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from pcbuild.adapters import (
    PDF_SITES,
    ROUTE_SITES,
    dedupe_offers,
    parse_reddit_posts,
    parse_site,
)
from pcbuild.fixture import FixtureStore
from pcbuild.mcp import MAX_PAGES, UnbrowseClient, UnbrowseError, chunk_pages
from pcbuild.pdftext import PdfTextError, coerce_price_list, fetch_published_pdf, is_file_refusal
from pcbuild.models import BuildResult, FetchResult, Offer, Page, Post, Timing
from pcbuild.pages import REDDIT_SUBS, as_mcp_page, learn_page, search_page
from pcbuild.profiles import Profile, resolve_profile
from pcbuild.select import select_build

LEARN_WAIT_MS = 120_000
PRICE_WAIT_MS = 45_000
FIELDS = ["*"]


@dataclass
class Step:
    op: str  # learn | pages | pdf
    phase: str
    pages: list[Page]
    site: str = ""


@dataclass
class Execution:
    offers: list[Offer] = field(default_factory=list)
    posts: list[Post] = field(default_factory=list)
    timings: list[Timing] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    learned: list[str] = field(default_factory=list)
    route_pages: int = 0


class Source(Protocol):
    def execute(self, steps: list[Step]) -> Execution: ...


def plan_learn(sites: list[str]) -> list[Step]:
    steps: list[Step] = []
    for site in sites:
        if site == "reddit":
            for sub in REDDIT_SUBS:
                page = learn_page("reddit", subreddit=sub)
                steps.append(Step(op="learn", phase="learn", pages=[page], site=f"reddit:{sub}"))
            continue
        page = learn_page(site)
        op = "pdf" if site in PDF_SITES else "learn"
        steps.append(Step(op=op, phase="learn", pages=[page], site=site))
    return steps


def plan_research(query: str, learned: set[str]) -> list[Step]:
    steps: list[Step] = []
    for sub in REDDIT_SUBS:
        key = f"reddit:{sub}"
        if key not in learned:
            steps.append(
                Step(op="learn", phase="learn", pages=[learn_page("reddit", subreddit=sub)], site=key)
            )
    pages = [search_page("reddit", query, category=None, subreddit=sub) for sub in REDDIT_SUBS]
    steps.append(Step(op="pages", phase="research", pages=pages, site="reddit"))
    return steps


def plan_price(query: str, learned: set[str], sites: list[str] | None = None) -> list[Step]:
    chosen = list(sites) if sites is not None else list(ROUTE_SITES) + list(PDF_SITES)
    steps: list[Step] = []
    route_pages: list[Page] = []
    for site in chosen:
        if site in PDF_SITES:
            continue
        if site == "reddit":
            if "reddit:buildapc" not in learned:
                steps.append(
                    Step(op="learn", phase="learn", pages=[learn_page("reddit")], site="reddit:buildapc")
                )
            route_pages.append(search_page("reddit", query, category=None))
            continue
        if site not in learned:
            steps.append(Step(op="learn", phase="learn", pages=[learn_page(site)], site=site))
        route_pages.append(search_page(site, query, category=_infer_category(query)))
    if route_pages:
        steps.append(Step(op="pages", phase="routes", pages=route_pages, site="routes"))
    for site in chosen:
        if site in PDF_SITES:
            page = search_page(site, query, category=_infer_category(query))
            steps.append(Step(op="pdf", phase="pdf", pages=[page], site=site))
    return steps


def plan_build(profile: Profile, learned: set[str]) -> list[Step]:
    steps = plan_research(profile.research_query, learned)
    cold: list[Step] = []
    pages: list[Page] = []
    for category, queries in profile.searches.items():
        for query in queries:
            for site in ROUTE_SITES:
                pages.append(search_page(site, query, category=category))
    for site in ROUTE_SITES:
        if site not in learned:
            cold.append(Step(op="learn", phase="learn", pages=[learn_page(site)], site=site))
    steps.extend(cold)
    if pages:
        steps.append(Step(op="pages", phase="routes", pages=pages, site="routes"))
    for site in PDF_SITES:
        pdf_pages = []
        for category, queries in profile.searches.items():
            for query in queries:
                pdf_pages.append(search_page(site, query, category=category))
        steps.append(Step(op="pdf", phase="pdf", pages=pdf_pages, site=site))
    return steps


def plan_crosscheck(picks: list[str]) -> list[Step]:
    pages = [search_page("reddit", pick, category=None, subreddit="buildapc") for pick in picks if pick]
    if not pages:
        return []
    return [Step(op="pages", phase="crosscheck", pages=pages, site="reddit")]


class LiveSource:
    def __init__(self, client: UnbrowseClient):
        self.client = client

    def execute(self, steps: list[Step]) -> Execution:
        execution = Execution()
        for step in steps:
            if step.op == "learn":
                page = step.pages[0]
                result = self._one(page, wait_ms=LEARN_WAIT_MS, phase="learn")
                execution.timings.append(_timing(result, "learn"))
                execution.warnings.extend(_warnings(result))
                if result.ok and result.how in {"called", "learned", "network"}:
                    execution.learned.append(step.site)
                elif result.how == "browse":
                    execution.warnings.append(
                        f"{page.site} opened in the node's browser ({page.url}). "
                        "This harness does not drive unbrowse_browse. Finish that page in the Unbrowse app, then learn again."
                    )
            elif step.op == "pdf":
                page = step.pages[0]
                result = self._one(page, wait_ms=LEARN_WAIT_MS, phase="pdf")
                execution.timings.append(_timing(result, "pdf"))
                execution.warnings.extend(_warnings(result))
                text = None
                try:
                    text = coerce_price_list(result.data)
                except (PdfTextError, ValueError) as exc:
                    execution.warnings.append(f"{page.site}: {exc}")
                if text is None and (is_file_refusal(result.error) or not result.data):
                    started = time.perf_counter()
                    try:
                        text = fetch_published_pdf(page.url)
                        wall = int((time.perf_counter() - started) * 1000)
                        execution.timings.append(
                            Timing(
                                site=page.site,
                                how="file",
                                ms=wall,
                                wall_ms=wall,
                                url=page.url,
                                phase="pdf",
                            )
                        )
                    except (PdfTextError, OSError) as exc:
                        execution.warnings.append(f"{page.site}: fetched as a file: {exc}")
                        continue
                if text is None:
                    execution.warnings.append(
                        f"{page.site} returned no price-list text. fields were {FIELDS}."
                    )
                    continue
                for query_page in step.pages:
                    execution.offers.extend(parse_site(query_page.site, text, query_page))
            elif step.op == "pages":
                self._pages(step, execution)
        execution.offers = dedupe_offers(execution.offers)
        execution.posts = _dedupe_posts(execution.posts)
        return execution

    def _one(self, page: Page, *, wait_ms: int, phase: str) -> FetchResult:
        started = time.perf_counter()
        try:
            payload = self.client.do(
                goal=page.goal,
                url=page.url,
                fields=list(FIELDS),
                wait_ms=wait_ms,
            )
            error = None
            ok = True
        except (UnbrowseError, OSError) as exc:
            payload = {}
            error = str(exc)
            ok = False
        wall = int((time.perf_counter() - started) * 1000)
        return _result_from_single(page, payload, ok=ok, error=error, wall_ms=wall)

    def _pages(self, step: Step, execution: Execution) -> None:
        chunks = chunk_pages([as_mcp_page(page) for page in step.pages], MAX_PAGES)
        offset = 0
        for chunk in chunks:
            started = time.perf_counter()
            try:
                payload = self.client.do(
                    goal="price PC parts",
                    pages=chunk,
                    fields=list(FIELDS),
                    wait_ms=PRICE_WAIT_MS,
                )
                error = None
            except (UnbrowseError, OSError) as exc:
                payload = {}
                error = str(exc)
            wall = int((time.perf_counter() - started) * 1000)
            batch = step.pages[offset : offset + len(chunk)]
            offset += len(chunk)
            execution.route_pages += len(batch)
            if error:
                execution.warnings.append(error)
                for page in batch:
                    execution.timings.append(
                        Timing(site=page.site, how="error", ms=None, wall_ms=wall, url=page.url, phase=step.phase)
                    )
                continue
            answers = payload.get("pages") if isinstance(payload, dict) else None
            batch_ms = payload.get("ms") if isinstance(payload, dict) else None
            if not isinstance(answers, list):
                execution.warnings.append(
                    f"Expected how=pages for {len(batch)} urls, got {payload.get('how') if isinstance(payload, dict) else type(payload).__name__}."
                )
                continue
            for index, page in enumerate(batch):
                answer = answers[index] if index < len(answers) else {}
                result = _result_from_page_answer(page, answer if isinstance(answer, dict) else {}, wall, batch_ms)
                execution.timings.append(_timing(result, step.phase))
                execution.warnings.extend(_warnings(result))
                _collect(page, result.data, execution)


class FixtureSource:
    def __init__(self, store: FixtureStore):
        self.store = store

    def execute(self, steps: list[Step]) -> Execution:
        execution = Execution()
        recorded = self.store.timings_ms()
        for step in steps:
            if step.op == "learn":
                page = step.pages[0]
                execution.timings.append(
                    Timing(
                        site=page.site,
                        how="fixture",
                        ms=recorded.get(page.site),
                        url=page.url,
                        recorded=True,
                        phase="learn",
                    )
                )
                execution.learned.append(step.site)
                continue
            if step.op == "pdf":
                text = self.store.load(step.site)
                for page in step.pages:
                    execution.offers.extend(parse_site(page.site, text, page))
                execution.timings.append(
                    Timing(
                        site=step.site,
                        how="fixture",
                        ms=recorded.get(step.site),
                        url=step.pages[0].url,
                        recorded=step.site in recorded,
                        phase="pdf",
                    )
                )
                continue
            if step.op == "pages":
                execution.route_pages += len(step.pages)
                seen_site: set[str] = set()
                for page in step.pages:
                    data = self.store.load(page.site)
                    _collect(page, data, execution)
                    if page.site not in seen_site:
                        seen_site.add(page.site)
                        execution.timings.append(
                            Timing(
                                site=page.site,
                                how="fixture",
                                ms=recorded.get(page.site),
                                url=page.url,
                                recorded=page.site in recorded,
                                phase=step.phase,
                            )
                        )
        execution.offers = dedupe_offers(execution.offers)
        execution.posts = _dedupe_posts(execution.posts)
        return execution


def run_learn(source: Source, sites: list[str] | None = None) -> Execution:
    chosen = list(sites) if sites else ["dynacore", "reddit", "amazon_sg", "carousell", "infinity", "fuwell"]
    return source.execute(plan_learn(chosen))


def run_research(source: Source, query: str, learned: set[str] | None = None) -> Execution:
    return source.execute(plan_research(query, learned or set()))


def run_price(
    source: Source,
    query: str,
    learned: set[str] | None = None,
    sites: list[str] | None = None,
) -> Execution:
    return source.execute(plan_price(query, learned or set(), sites))


def run_build(
    source: Source,
    profile_name: str,
    budget: float,
    learned: set[str] | None = None,
    *,
    example_label: str | None = None,
    example_note: str | None = None,
) -> BuildResult:
    profile = resolve_profile(profile_name)
    known = set(learned or set())
    execution = source.execute(plan_build(profile, known))
    lines, alternatives, totals = select_build(execution.offers, budget, profile)
    cross = source.execute(plan_crosscheck([line.pick for line in lines]))
    posts = _dedupe_posts(execution.posts + cross.posts)
    timings = execution.timings + cross.timings
    caveats = _caveats(lines, posts)
    return BuildResult(
        profile=profile.id,
        profile_label=profile.label,
        budget=budget,
        lines=lines,
        alternatives=alternatives,
        totals=totals,
        timings=timings,
        posts=posts,
        caveats=caveats,
        warnings=execution.warnings + cross.warnings,
        example_label=example_label,
        example_note=example_note,
        route_pages=execution.route_pages + cross.route_pages,
        learned=execution.learned,
    )


def describe_steps(steps: list[Step]) -> list[dict[str, Any]]:
    """The MCP calls a plan will make. Learn and PDF steps are one URL each."""
    described: list[dict[str, Any]] = []
    for step in steps:
        if step.op == "pages":
            described.append(
                {
                    "op": "unbrowse_do",
                    "phase": step.phase,
                    "fields": list(FIELDS),
                    "wait_ms": PRICE_WAIT_MS,
                    "goal": "price PC parts",
                    "pages": [{**as_mcp_page(page), "site": page.site} for page in step.pages],
                }
            )
            continue
        page = step.pages[0]
        described.append(
            {
                "op": "unbrowse_do",
                "phase": step.phase,
                "sequential": True,
                "site": step.site,
                "fields": list(FIELDS),
                "wait_ms": LEARN_WAIT_MS,
                "goal": page.goal,
                "url": page.url,
            }
        )
    return described


def load_learned(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    sites = data.get("sites") if isinstance(data, dict) else None
    if not isinstance(sites, list):
        return set()
    return {str(site) for site in sites}


def save_learned(path: Path, sites: set[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"sites": sorted(sites)}
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _collect(page: Page, data: Any, execution: Execution) -> None:
    if page.site == "reddit":
        execution.posts.extend(parse_reddit_posts(data, page.query))
        return
    execution.offers.extend(parse_site(page.site, data, page))


def _infer_category(query: str) -> str:
    text = query.casefold()
    if any(token in text for token in ("rtx", "rx ", "geforce", "radeon", "9070", "5070")):
        return "gpu"
    if any(token in text for token in ("ddr", "vengeance", "fury", "krrb", "t-create", "ram")):
        return "ram"
    if any(token in text for token in ("b650", "b850", "x870", "motherboard", "wifi")):
        return "motherboard"
    if any(token in text for token in ("nvme", "ssd", "exceria", "sn7100", "1tb")):
        return "ssd"
    if any(token in text for token in ("psu", "850w", "650w", "a850", "power")):
        return "psu"
    if any(token in text for token in ("ryzen", "7800", "7600", "9800", "cpu")):
        return "cpu"
    return "unknown"


def _timing(result: FetchResult, phase: str) -> Timing:
    return Timing(
        site=result.page.site,
        how=result.how,
        ms=result.ms if result.ms is not None else result.wall_ms,
        wall_ms=result.wall_ms,
        url=result.page.url,
        recorded=result.recorded,
        phase=phase,
    )


def _warnings(result: FetchResult) -> list[str]:
    notes: list[str] = []
    if result.error:
        notes.append(f"{result.page.site}: {result.error}")
    elif result.ok and result.data is None and result.how not in {"working", "browse"}:
        notes.append(
            f"{result.page.site} data was null with fields {FIELDS}. "
            "The route may need unbrowse_judge, or the page is not the search you asked for."
        )
    return notes


def _result_from_single(page: Page, payload: dict[str, Any], *, ok: bool, error: str | None, wall_ms: int) -> FetchResult:
    how = str(payload.get("how") or ("error" if error else "called"))
    result = payload.get("result") if isinstance(payload.get("result"), dict) else {}
    data = result.get("data") if result else payload.get("data")
    ms = result.get("ms") if isinstance(result.get("ms"), int) else payload.get("ms")
    if isinstance(payload.get("error"), str) and not error:
        error = payload["error"]
        ok = False
    if how in {"browse", "error"}:
        ok = how != "error" and ok
    return FetchResult(
        page=page,
        how=how,
        ok=ok and how != "error",
        data=data,
        error=error,
        ms=ms if isinstance(ms, int) else None,
        wall_ms=wall_ms,
    )


def _result_from_page_answer(page: Page, answer: dict[str, Any], wall_ms: int, batch_ms: Any) -> FetchResult:
    how = str(answer.get("how") or "called")
    data = answer.get("data")
    error = answer.get("error") if isinstance(answer.get("error"), str) else None
    ms = answer.get("ms") if isinstance(answer.get("ms"), int) else None
    ok = bool(answer.get("ok", how in {"called", "learned", "network"})) and not error
    return FetchResult(
        page=page,
        how=how,
        ok=ok,
        data=data,
        error=error,
        ms=ms,
        wall_ms=wall_ms,
        batch_ms=batch_ms if isinstance(batch_ms, int) else None,
    )


def _dedupe_posts(posts: list[Post]) -> list[Post]:
    seen: set[str] = set()
    out: list[Post] = []
    for post in posts:
        key = post.url or post.title
        if key in seen:
            continue
        seen.add(key)
        out.append(post)
    return out


def _caveats(lines: list, posts: list[Post]) -> list[str]:
    notes: list[str] = []
    sources = {line.source for line in lines}
    if sources & {"Infinity", "Fuwell"}:
        notes.append(
            "Infinity and Fuwell figures are read from their published price lists "
            "(pdftotext -layout when the shop file is a PDF). "
            "Columns interleave. Confirm the cell, the capacity, and the list date with the shop."
        )
    if "Amazon.sg" in sources:
        notes.append(
            "Amazon.sg prices are parsed from search text. Confirm the buy-box price, the seller, and the condition."
        )
    if "Carousell" in sources or any(line.condition == "used" for line in lines):
        notes.append(
            "Carousell listings need a check with the seller. The price can be stale, the card can differ, and a title can omit the condition."
        )
    if posts and all(post.titles_only for post in posts):
        notes.append("Reddit results are titles only. Treat them as signals about what people are discussing.")
    elif posts:
        notes.append("Reddit excerpts are signals. Read the thread before treating one as a review.")
    notes.append("The total leaves out the case and the CPU cooler.")
    notes.append("Dynacore prices come from Shopify suggest.json. Shop prices move daily. Re-run before you pay.")
    return notes
