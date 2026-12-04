"""Per-site parsers. Each one turns a recorded or live Unbrowse payload into offers."""

from __future__ import annotations

import re
from typing import Any

from pcbuild.match import parse_price, title_matches
from pcbuild.models import Offer, Page, Post

ROUTE_SITES = ("dynacore", "amazon_sg", "carousell")
PDF_SITES = ("infinity", "fuwell")
ALL_SITES = ("dynacore", "reddit", "amazon_sg", "carousell", "infinity", "fuwell")

SOURCE_LABEL = {
    "dynacore": "Dynacore",
    "amazon_sg": "Amazon.sg",
    "carousell": "Carousell",
    "infinity": "Infinity",
    "fuwell": "Fuwell",
    "reddit": "Reddit",
}


def dedupe_offers(offers: list[Offer]) -> list[Offer]:
    seen: set[tuple] = set()
    out: list[Offer] = []
    for offer in offers:
        key = offer.key()
        if key in seen:
            continue
        seen.add(key)
        out.append(offer)
    return out


def _offer(
    *,
    page: Page,
    title: str,
    price: float | None,
    condition: str,
    url: str = "",
    uncertain: bool = False,
    ambiguous: bool = False,
    note: str = "",
    list_date: str | None = None,
) -> Offer:
    return Offer(
        category=page.category or "unknown",
        title=re.sub(r"\s+", " ", title).strip(),
        price=price,
        source=SOURCE_LABEL.get(page.site, page.site),
        condition=condition,
        url=url,
        uncertain=uncertain,
        ambiguous=ambiguous,
        note=note,
        query=page.query,
        list_date=list_date,
    )


def _walk_products(data: Any) -> list[Any]:
    """Find the first list of product-like dicts in a Shopify or unwrapped payload."""
    if isinstance(data, list):
        return data
    if not isinstance(data, dict):
        return []
    resources = data.get("resources")
    if isinstance(resources, dict):
        results = resources.get("results")
        if isinstance(results, dict) and isinstance(results.get("products"), list):
            return results["products"]
    results = data.get("results")
    if isinstance(results, dict) and isinstance(results.get("products"), list):
        return results["products"]
    for key in ("products", "items"):
        if isinstance(data.get(key), list):
            return data[key]
    return []


def parse_dynacore(data: Any, page: Page) -> list[Offer]:
    offers: list[Offer] = []
    for product in _walk_products(data):
        if not isinstance(product, dict):
            continue
        title = str(product.get("title") or product.get("name") or "").strip()
        if not title or (page.query and not title_matches(title, page.query)):
            continue
        if product.get("available") is False:
            continue
        price = parse_price(product.get("price"))
        if price is None:
            price = parse_price(product.get("price_min"))
        url = str(product.get("url") or "")
        if url.startswith("/"):
            url = "https://dynacoretech.com" + url
        offers.append(
            _offer(
                page=page,
                title=title,
                price=price,
                condition="new",
                url=url,
                uncertain=False,
                note="Shopify suggest.json price",
            )
        )
    return offers


_AMAZON_PRICE = re.compile(
    r"(?:S\$|SGD|\$)\s*([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{2})?",
    re.I,
)


def parse_amazon(data: Any, page: Page) -> list[Offer]:
    """Amazon.sg search is text. Prices are often a snippet, a third-party offer, or used."""
    text = _as_text(data)
    if not text:
        return []
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    offers: list[Offer] = []
    for index, line in enumerate(lines):
        match = _AMAZON_PRICE.search(line)
        if not match:
            continue
        title = _title_before(lines, index)
        if not title or (page.query and not title_matches(title, page.query)):
            continue
        window = " ".join(lines[max(0, index - 3) : index + 1])
        condition = "used" if re.search(r"\bused\b", window, re.I) else "new"
        offers.append(
            _offer(
                page=page,
                title=title,
                price=parse_price(match.group(0)),
                condition=condition,
                uncertain=True,
                note="Amazon.sg text parse; confirm it is the buy-box price and the condition",
            )
        )
    return dedupe_offers(offers)


_AMAZON_CHROME = re.compile(
    r"""^(
        price,\s*product\s*page|
        \d+(?:\.\d+)?\s*out of 5 stars|
        \(\d+(?:\.\d+)?[kKmM]?\)|
        \d+(?:\.\d+)?|
        \d+\+?\s*bought in past month|
        best seller|
        in processors|
        add to cart|
        get|
        off|
        sponsored|
        overall pick|
        amazon'?s choice|
        limited time deal|
        check each product page.*|
        results|
        sort by:|
        featured|
        new
    )$""",
    re.I | re.X,
)


def _title_before(lines: list[str], index: int) -> str:
    for cursor in range(index - 1, max(-1, index - 14), -1):
        candidate = lines[cursor].strip()
        if not candidate or _AMAZON_PRICE.search(candidate):
            continue
        if candidate.casefold() in {"new", "sponsored", "free delivery"}:
            continue
        if re.fullmatch(r"used.*", candidate, re.I):
            continue
        if _AMAZON_CHROME.fullmatch(candidate):
            continue
        if len(candidate) < 8:
            continue
        return candidate
    return ""


def _as_text(data: Any) -> str:
    if data is None:
        return ""
    if isinstance(data, str):
        return data
    if isinstance(data, dict):
        for key in ("text", "body", "content", "layout", "html"):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                return value
    return ""


def _listing_dicts(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if not isinstance(data, dict):
        return []
    for key in ("listings", "products", "results", "items"):
        value = data.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
    inner = data.get("data")
    if isinstance(inner, list):
        return [item for item in inner if isinstance(item, dict)]
    if isinstance(inner, dict):
        return _listing_dicts(inner)
    return []


def parse_carousell(data: Any, page: Page) -> list[Offer]:
    offers: list[Offer] = []
    listings = _listing_dicts(data)
    if listings:
        for item in listings:
            title = str(item.get("title") or item.get("name") or "").strip()
            if not title or (page.query and not title_matches(title, page.query)):
                continue
            raw_condition = str(item.get("condition") or item.get("status") or "")
            blob = f"{title} {raw_condition}"
            if re.search(r"\b(brand new|sealed|new)\b", blob, re.I) and not re.search(
                r"\bused\b", blob, re.I
            ):
                condition = "new"
            else:
                condition = "used"
            url = str(item.get("url") or item.get("link") or "")
            offers.append(
                _offer(
                    page=page,
                    title=title,
                    price=parse_price(item.get("price") if "price" in item else item.get("price_formatted")),
                    condition=condition,
                    url=url,
                    uncertain=True,
                    note="Carousell listing; confirm the seller, condition, and that the price is live",
                )
            )
        return offers
    # Text fallback, same honesty flag.
    text = _as_text(data)
    if not text:
        return []
    for block in re.split(r"\n\s*\n", text):
        price_match = re.search(r"(?:S\$|\$)\s*[0-9][0-9,]*(?:\.[0-9]{2})?", block)
        if not price_match:
            continue
        title = block.strip().splitlines()[0].strip()
        if page.query and not title_matches(title, page.query):
            continue
        offers.append(
            _offer(
                page=page,
                title=title,
                price=parse_price(price_match.group(0)),
                condition="used",
                uncertain=True,
                note="Carousell text parse; listing may be stale or incomplete",
            )
        )
    return dedupe_offers(offers)


def parse_reddit_posts(data: Any, query: str = "") -> list[Post]:
    raw_posts = _reddit_children(data)
    posts: list[Post] = []
    for item in raw_posts:
        title = str(item.get("title") or "").strip()
        if not title:
            continue
        if query and not title_matches(title, query) and not _loose_query(title, query):
            continue
        body = str(item.get("selftext") or item.get("body") or item.get("excerpt") or "").strip()
        permalink = str(item.get("permalink") or item.get("url") or "")
        if permalink.startswith("/"):
            permalink = "https://www.reddit.com" + permalink
        score = item.get("score")
        posts.append(
            Post(
                title=title,
                url=permalink,
                score=int(score) if isinstance(score, int) else None,
                excerpt=body[:280],
                titles_only=not bool(body),
                subreddit=str(item.get("subreddit") or ""),
            )
        )
    return posts


def _loose_query(title: str, query: str) -> bool:
    """Research queries are sentences. Keep a post that shares one model-like token."""
    from pcbuild.match import significant

    wanted = [token for token in significant(query) if any(ch.isdigit() for ch in token)]
    if not wanted:
        return False
    have = set(significant(title))
    return any(token in have for token in wanted)


def _reddit_children(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if not isinstance(data, dict):
        return []
    listing = data.get("data")
    if isinstance(listing, dict) and isinstance(listing.get("children"), list):
        out = []
        for child in listing["children"]:
            if isinstance(child, dict) and isinstance(child.get("data"), dict):
                out.append(child["data"])
            elif isinstance(child, dict):
                out.append(child)
        return out
    if isinstance(data.get("posts"), list):
        return [item for item in data["posts"] if isinstance(item, dict)]
    from_links = _reddit_from_links(data.get("links"))
    if from_links:
        return from_links
    text = data.get("text")
    if isinstance(text, str) and text.strip():
        return _reddit_from_search_text(text)
    return []


def _reddit_from_links(links: Any) -> list[dict[str, Any]]:
    if not isinstance(links, list):
        return []
    posts: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in links:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "")
        title = str(item.get("text") or "").strip()
        if "/comments/" not in url or not title:
            continue
        if title.lower() in {"comments", "votes", "vote", "share"}:
            continue
        if url in seen:
            continue
        seen.add(url)
        if title.lower().startswith("title:"):
            title = title[6:].strip()
        sub = ""
        parts = url.split("/r/")
        if len(parts) > 1:
            sub = parts[1].split("/", 1)[0]
        posts.append({"title": title, "url": url, "permalink": url, "subreddit": sub})
    return posts


def _reddit_from_search_text(text: str) -> list[dict[str, Any]]:
    skip = {
        "show results from",
        "all of reddit",
        "votes",
        "vote",
        "comments",
        "comment",
        "share",
        "·",
        "",
    }
    posts: list[dict[str, Any]] = []
    seen: set[str] = set()
    sub = ""
    for raw in text.splitlines():
        line = raw.strip()
        low = line.casefold()
        if low.startswith("r/") and "/" not in line[2:]:
            sub = line[2:]
            continue
        if low in skip or low.startswith("r/"):
            continue
        if line.startswith("Title:"):
            line = line[6:].strip()
        if len(line) < 16:
            continue
        key = line.casefold()
        if key in seen:
            continue
        seen.add(key)
        posts.append({"title": line, "subreddit": sub})
    return posts


_DATE_RE = re.compile(r"\b(\d{1,2}/\d{1,2}/20\d{2})\b")
_PRICE_TOKEN = re.compile(r"(?<![A-Za-z0-9.])(\d{1,3}(?:,\d{3})+|\d{2,5})(?![A-Za-z0-9])")


def price_tokens_in_cell(cell: str) -> list[str]:
    """Standalone prices. Skips CL36, PC6000, 32GB, 850W, and dates."""
    found: list[str] = []
    for match in _PRICE_TOKEN.finditer(cell):
        start, end = match.span(1)
        prefix = cell[max(0, start - 8) : start]
        suffix = cell[end : end + 6]
        if start > 0 and cell[start - 1] == "/":
            continue
        if end < len(cell) and cell[end] == "/":
            continue
        if re.search(r"(CL|PC|DDR\s*[45])\s*-?\s*$", prefix, re.I):
            continue
        if re.match(r"\s*(GB|TB|W|MHz|GHz|MB/s)\b", suffix, re.I):
            continue
        found.append(match.group(1))
    return found



def _peel_leading_prices(cell: str) -> tuple[str, list[str]]:
    """Strip prices glued to the front of a title from the previous column."""
    peeled: list[str] = []
    rest = cell.strip()
    while rest:
        prices = price_tokens_in_cell(rest)
        if not prices:
            break
        match = re.match(rf"{re.escape(prices[0])}\s+(.*)$", rest)
        if not match:
            break
        peeled.append(prices[0])
        rest = match.group(1).strip()
    return rest, peeled


def parse_price_list(text: str, page: Page) -> list[Offer]:
    """Parse `pdftotext -layout` text. Columns are split on two or more spaces.

    One price in the matching cell is still flagged uncertain: these lists
    interleave bundle columns, and a clean cell can be the wrong capacity.
    Several prices, or the word Ask, do not become a single figure.
    """
    if not text or not page.query:
        return []
    dates = _DATE_RE.findall(text)
    list_date = dates[0] if dates else None
    offers: list[Offer] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        cells = re.split(r"\s{2,}", stripped)
        cleaned: list[str] = []
        for cell in cells:
            # A previous column's price often glues to the start of the next title.
            rest, _peeled = _peel_leading_prices(cell)
            cleaned.append(rest or cell)
        matched_at = [index for index, cell in enumerate(cleaned) if title_matches(cell, page.query)]
        if not matched_at and len(cleaned) == 1 and title_matches(stripped, page.query):
            matched_at = [0]
        for index in matched_at:
            neighbor = cleaned[index + 1] if index + 1 < len(cleaned) else ""
            offers.append(_cell_offer(cleaned[index], page, list_date, neighbor=neighbor))
    return dedupe_offers(offers)


def _strip_prices(cell: str, prices: list[str]) -> str:
    title = cell
    for price in prices:
        title = re.sub(rf"(?<!\d){re.escape(price)}(?!\d)", " ", title, count=1)
    return re.sub(r"\s+", " ", title).strip()


def _cell_offer(cell: str, page: Page, list_date: str | None, neighbor: str = "") -> Offer:
    prices = price_tokens_in_cell(cell)
    title = _strip_prices(cell, prices) or cell
    if not prices and neighbor:
        neighbor_prices = price_tokens_in_cell(neighbor)
        if len(neighbor_prices) == 1:
            extra = _strip_prices(neighbor, neighbor_prices)
            if extra:
                title = f"{title} {extra}".strip()
            prices = neighbor_prices
    shop = SOURCE_LABEL.get(page.site, page.site)
    base = f"{shop} price list"
    if list_date:
        base += f" dated {list_date}"
    if re.search(r"\bAsk\b", cell) and not prices:
        return _offer(
            page=page,
            title=title,
            price=None,
            condition="new",
            url=page.url,
            uncertain=True,
            ambiguous=True,
            note=base + "; the cell says Ask",
            list_date=list_date,
        )
    if len(prices) == 1:
        return _offer(
            page=page,
            title=title,
            price=parse_price(prices[0]),
            condition="new",
            url=page.url,
            uncertain=True,
            note=base + "; one figure in this cell, confirm the column with the shop",
            list_date=list_date,
        )
    if len(prices) > 1:
        shown = ", ".join(prices)
        return _offer(
            page=page,
            title=title,
            price=None,
            condition="new",
            url=page.url,
            uncertain=True,
            ambiguous=True,
            note=base + f"; columns interleave, candidate numbers {shown}. No single price used",
            list_date=list_date,
        )
    return _offer(
        page=page,
        title=title,
        price=None,
        condition="new",
        url=page.url,
        uncertain=True,
        ambiguous=True,
        note=base + "; no standalone price in the matching cell",
        list_date=list_date,
    )


PARSERS = {
    "dynacore": parse_dynacore,
    "amazon_sg": parse_amazon,
    "carousell": parse_carousell,
    "infinity": parse_price_list,
    "fuwell": parse_price_list,
}


def parse_site(site: str, data: Any, page: Page) -> list[Offer]:
    if site in PDF_SITES:
        return parse_price_list(_as_text(data) or (data if isinstance(data, str) else ""), page)
    parser = PARSERS.get(site)
    if parser is None:
        return []
    return parser(data, page)
