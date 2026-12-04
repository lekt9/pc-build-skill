"""Shop URLs. The harness sends these as JSON strings, never through a shell.

`unb do` on zsh still needs the URL in single quotes: zsh globs `?` and `[`.
"""

from __future__ import annotations

from urllib.parse import quote, quote_plus

DYNACORE_ORIGIN = "https://dynacoretech.com"
AMAZON_ORIGIN = "https://www.amazon.sg"
CAROUSELL_ORIGIN = "https://www.carousell.sg"
REDDIT_ORIGIN = "https://www.reddit.com"
INFINITY_LIST_URL = "https://infinitycomputer.com.sg/api/pricelist"
# The shop publishes this path over http (fuwell.com.sg). Don't invent a mirror.
FUWELL_LIST_URL = "http://www.fuwell.com.sg/uploads/pricelist/fuwell.pdf"

# Same words every call: Unbrowse finds the route by the goal text.
GOALS = {
    "dynacore": "search Dynacore products",
    "reddit": "search Reddit PC build posts",
    "amazon_sg": "search Amazon.sg",
    "carousell": "search Carousell listings",
    "infinity": "download Infinity Computer price list",
    "fuwell": "download Fuwell price list",
}

SEED_QUERY = {
    "dynacore": "Ryzen 7 7800X3D",
    "reddit": "7800X3D",
    "amazon_sg": "RTX 5070",
    "carousell": "RTX 5070",
    "infinity": "",
    "fuwell": "",
}


def quote_for_zsh(url: str) -> str:
    """Single-quote a URL for zsh. The Python client does not need this."""
    return "'" + url.replace("'", "'\\''") + "'"


def dynacore_url(query: str) -> str:
    # Brackets stay literal, matching Shopify's suggest.json docs.
    q = quote_plus(query)
    return (
        f"{DYNACORE_ORIGIN}/search/suggest.json"
        f"?q={q}&resources[type]=product&resources[limit]=10"
    )


def amazon_url(query: str) -> str:
    return f"{AMAZON_ORIGIN}/s?k={quote_plus(query)}"


def carousell_url(query: str) -> str:
    return f"{CAROUSELL_ORIGIN}/search/{quote(query, safe='')}/"


def reddit_url(query: str, subreddit: str = "buildapc") -> str:
    q = quote_plus(query)
    # The HTML search page is the warm route on this node. /search.json
    # opened the node's browser (how: browse); this harness does not drive
    # unbrowse_browse.
    return (
        f"{REDDIT_ORIGIN}/r/{quote(subreddit, safe='')}/search/"
        f"?q={q}&restrict_sr=1&sort=relevance"
    )
