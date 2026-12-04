"""Parsers against the recorded 3 Dec 2026 fixture payloads."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from pcbuild.adapters import (
    parse_amazon,
    parse_carousell,
    parse_dynacore,
    parse_price_list,
    parse_reddit_posts,
    price_tokens_in_cell,
)
from pcbuild.models import Page
from pcbuild.match import title_matches

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "example-2026-12-03"


def page(site: str, query: str, category: str) -> Page:
    return Page(site=site, url="https://example.test/" + site, goal="goal", query=query, category=category)


class TitleMatchTests(unittest.TestCase):
    def test_model_qualifiers_do_not_collapse(self) -> None:
        self.assertTrue(title_matches("ASUS TUF Gaming GeForce RTX 5070 12GB", "RTX 5070"))
        self.assertFalse(title_matches("RTX 5070 Ti 16GB", "RTX 5070"))
        self.assertTrue(title_matches("Sapphire Pulse RX 9070 XT", "RX 9070 XT"))
        self.assertFalse(title_matches("Sapphire Pulse RX 9070 XT", "RX 9070"))
        self.assertTrue(title_matches("AMD Ryzen 7 7800X3D", "Ryzen 7 7800X3D"))
        self.assertFalse(title_matches("AMD Ryzen 5 7600", "Ryzen 7 7800X3D"))
        self.assertFalse(title_matches("ASUS TUF GAMING B650M-E WIFI", "TUF B650-E WIFI"))


class DynacoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.payload = json.loads((FIXTURE / "dynacore.json").read_text(encoding="utf-8"))

    def test_suggest_json_price_and_sold_out(self) -> None:
        offers = parse_dynacore(self.payload, page("dynacore", "Ryzen 7 7800X3D", "cpu"))
        self.assertEqual(len(offers), 1)
        self.assertEqual(offers[0].title, "AMD Ryzen 7 7800X3D")
        self.assertEqual(offers[0].price, 420)
        self.assertEqual(offers[0].condition, "new")
        self.assertFalse(offers[0].uncertain)
        self.assertTrue(offers[0].url.startswith("https://dynacoretech.com/products/"))

    def test_unwrapped_results_products(self) -> None:
        offers = parse_dynacore(
            {"results": {"products": [{"title": "AMD Ryzen 5 7600", "price": "199.00", "available": True}]}},
            page("dynacore", "Ryzen 5 7600", "cpu"),
        )
        self.assertEqual(offers[0].price, 199)


class AmazonTests(unittest.TestCase):
    def test_text_prices_are_uncertain_and_condition_is_read(self) -> None:
        text = (FIXTURE / "amazon_sg.txt").read_text(encoding="utf-8")
        offers = parse_amazon(text, page("amazon_sg", "RTX 5070", "gpu"))
        by_price = {offer.price: offer for offer in offers}
        self.assertEqual(by_price[1281].condition, "new")
        self.assertEqual(by_price[1150].condition, "used")
        self.assertTrue(all(offer.uncertain for offer in offers))
        self.assertIn("buy-box", by_price[1281].note)


class CarousellTests(unittest.TestCase):
    def test_listings_default_to_used_and_stay_flagged(self) -> None:
        payload = json.loads((FIXTURE / "carousell.json").read_text(encoding="utf-8"))
        offers = parse_carousell(payload, page("carousell", "RTX 5070", "gpu"))
        self.assertEqual(len(offers), 1)
        self.assertEqual(offers[0].price, 1098)
        self.assertEqual(offers[0].condition, "used")
        self.assertTrue(offers[0].uncertain)
        cpu = parse_carousell(payload, page("carousell", "Ryzen 7 7800X3D", "cpu"))
        self.assertEqual(cpu[0].price, 400)
        self.assertEqual(cpu[0].condition, "used")


class RedditTests(unittest.TestCase):
    def test_empty_selftext_is_titles_only(self) -> None:
        payload = json.loads((FIXTURE / "reddit.json").read_text(encoding="utf-8"))
        posts = parse_reddit_posts(payload, "7800X3D esports 1080p 240Hz")
        self.assertEqual(len(posts), 1)
        self.assertTrue(posts[0].titles_only)
        self.assertTrue(posts[0].url.startswith("https://www.reddit.com/r/buildapc/"))
        self.assertEqual(posts[0].score, 120)


class PriceListTests(unittest.TestCase):
    def test_one_price_in_a_cell_is_kept_and_flagged(self) -> None:
        text = (FIXTURE / "infinity.txt").read_text(encoding="utf-8")
        offers = parse_price_list(text, page("infinity", "Vengeance RGB RS", "ram"))
        self.assertEqual(len(offers), 1)
        self.assertEqual(offers[0].price, 659)
        self.assertTrue(offers[0].uncertain)
        self.assertFalse(offers[0].ambiguous)
        self.assertEqual(offers[0].list_date, "11/28/2026")
        self.assertIn("32GB", offers[0].title)
        self.assertNotIn("659", offers[0].title)

    def test_cl30_alternatives(self) -> None:
        text = (FIXTURE / "infinity.txt").read_text(encoding="utf-8")
        create = parse_price_list(text, page("infinity", "T-Create Expert", "ram"))
        priced = [offer for offer in create if offer.price is not None]
        self.assertEqual(priced[0].price, 709)
        asked = [offer for offer in create if offer.price is None]
        self.assertTrue(asked and asked[0].ambiguous)
        king = parse_price_list(text, page("infinity", "KingBank KRRB", "ram"))
        self.assertEqual(king[0].price, 759)

    def test_interleaved_columns_are_not_a_single_price(self) -> None:
        text = (FIXTURE / "fuwell.txt").read_text(encoding="utf-8")
        offers = parse_price_list(text, page("fuwell", "B650M-E", "motherboard"))
        self.assertEqual(len(offers), 1)
        self.assertIsNone(offers[0].price)
        self.assertTrue(offers[0].ambiguous)
        self.assertIn("299", offers[0].note)
        self.assertEqual(offers[0].list_date, "28/11/2026")
        self.assertEqual(price_tokens_in_cell("DDR5-6000 CL36 659"), ["659"])
        self.assertEqual(price_tokens_in_cell("11/28/2026"), [])


if __name__ == "__main__":
    unittest.main()
