"""Page requests. Learn and search for one site share a goal string; the query lives in the URL."""

from __future__ import annotations

from pcbuild.models import Page
from pcbuild.urls import (
    GOALS,
    SEED_QUERY,
    amazon_url,
    carousell_url,
    dynacore_url,
    reddit_url,
)

REDDIT_SUBS = ("buildapc", "buildapcsales", "hardware")
PRICE_GOAL = "price PC parts"
RESEARCH_GOAL = "search Reddit PC build posts"


def learn_page(site: str, subreddit: str = "buildapc") -> Page:
    query = SEED_QUERY.get(site, "")
    return search_page(site, query, category=None, subreddit=subreddit, kind="learn")


def search_page(
    site: str,
    query: str,
    category: str | None,
    subreddit: str = "buildapc",
    kind: str | None = None,
) -> Page:
    goal = GOALS[site]
    if site == "dynacore":
        url = dynacore_url(query or SEED_QUERY["dynacore"])
        page_kind = "route"
    elif site == "amazon_sg":
        url = amazon_url(query or SEED_QUERY["amazon_sg"])
        page_kind = "route"
    elif site == "carousell":
        url = carousell_url(query or SEED_QUERY["carousell"])
        page_kind = "route"
    elif site == "reddit":
        url = reddit_url(query or SEED_QUERY["reddit"], subreddit)
        page_kind = "route"
    elif site == "infinity":
        from pcbuild.urls import INFINITY_LIST_URL

        url = INFINITY_LIST_URL
        page_kind = "pdf"
    elif site == "fuwell":
        from pcbuild.urls import FUWELL_LIST_URL

        url = FUWELL_LIST_URL
        page_kind = "pdf"
    else:
        raise KeyError(site)
    return Page(
        site=site,
        url=url,
        goal=goal,
        query=query,
        category=category,
        kind=kind or page_kind,
    )


def as_mcp_page(page: Page) -> dict[str, str]:
    """One `pages[]` item. The page goal wins over the batch goal."""
    return {"url": page.url, "goal": page.goal}
