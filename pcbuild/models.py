"""Shared records. Prices are Singapore dollars."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Page:
    site: str
    url: str
    goal: str
    query: str = ""
    category: str | None = None
    kind: str = "route"  # route | pdf


@dataclass
class FetchResult:
    page: Page
    how: str
    ok: bool
    data: Any = None
    error: str | None = None
    ms: int | None = None
    wall_ms: int | None = None
    recorded: bool = False
    batch_ms: int | None = None


@dataclass
class Offer:
    category: str
    title: str
    price: float | None
    source: str
    condition: str  # new | used | unknown
    url: str = ""
    uncertain: bool = False
    ambiguous: bool = False
    note: str = ""
    query: str = ""
    list_date: str | None = None

    def key(self) -> tuple:
        price = None if self.price is None else round(self.price, 2)
        return (
            self.category,
            self.title.casefold(),
            price,
            self.source,
            self.condition,
        )


@dataclass
class BuildLine:
    part: str
    pick: str
    price: float
    source: str
    condition: str
    url: str = ""
    uncertain: bool = False
    note: str = ""
    list_date: str | None = None


@dataclass
class Timing:
    site: str
    how: str
    ms: int | None
    wall_ms: int | None = None
    url: str = ""
    recorded: bool = False
    phase: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Post:
    title: str
    url: str
    score: int | None
    excerpt: str
    titles_only: bool
    subreddit: str = ""


@dataclass
class BuildResult:
    profile: str
    profile_label: str
    budget: float
    lines: list[BuildLine]
    alternatives: dict[str, list[Offer]]
    totals: dict[str, Any]
    timings: list[Timing]
    posts: list[Post]
    caveats: list[str]
    warnings: list[str] = field(default_factory=list)
    example_label: str | None = None
    example_note: str | None = None
    route_pages: int = 0
    learned: list[str] = field(default_factory=list)

    @property
    def titles_only(self) -> bool:
        return bool(self.posts) and all(p.titles_only for p in self.posts)
