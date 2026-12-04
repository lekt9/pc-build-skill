"""Learn stays sequential. Warm price and research calls use one pages batch."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from pcbuild.engine import (
    FixtureSource,
    LiveSource,
    describe_steps,
    plan_build,
    plan_learn,
    plan_price,
    plan_research,
    run_price,
)
from pcbuild.fixture import FixtureStore
from pcbuild.profiles import resolve_profile

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "example-2026-12-03"
WARM = {
    "dynacore",
    "amazon_sg",
    "carousell",
    "reddit:buildapc",
    "reddit:buildapcsales",
    "reddit:hardware",
}


class PlanTests(unittest.TestCase):
    def test_learn_is_one_url_at_a_time_and_always_sends_fields(self) -> None:
        steps = describe_steps(plan_learn(["dynacore", "reddit", "amazon_sg", "carousell", "infinity", "fuwell"]))
        self.assertGreaterEqual(len(steps), 6)
        self.assertTrue(all("pages" not in step for step in steps))
        self.assertTrue(all(step["sequential"] and step["fields"] == ["*"] for step in steps))
        reddit = [step for step in steps if str(step["site"]).startswith("reddit")]
        self.assertEqual(len(reddit), 3)
        self.assertEqual(reddit[0]["goal"], reddit[1]["goal"])
        urls = [step["url"] for step in reddit]
        self.assertEqual(len(set(urls)), 3)

    def test_warm_price_is_one_pages_batch_then_pdfs(self) -> None:
        steps = describe_steps(plan_price("RTX 5070", set(WARM)))
        page_steps = [step for step in steps if "pages" in step]
        sequential = [step for step in steps if step.get("sequential")]
        self.assertEqual(len(page_steps), 1)
        self.assertEqual({page["site"] for page in page_steps[0]["pages"]}, {"dynacore", "amazon_sg", "carousell"})
        self.assertTrue(all(page["goal"] for page in page_steps[0]["pages"]))
        self.assertEqual(page_steps[0]["fields"], ["*"])
        self.assertEqual([step["site"] for step in sequential], ["infinity", "fuwell"])

    def test_cold_price_learns_before_the_batch(self) -> None:
        steps = describe_steps(plan_price("RTX 5070", set()))
        kinds = ["pages" if "pages" in step else "one" for step in steps]
        self.assertEqual(kinds, ["one", "one", "one", "pages", "one", "one"])
        self.assertLess(kinds.index("one"), kinds.index("pages"))

    def test_research_replays_three_subs_together_once_warm(self) -> None:
        steps = describe_steps(plan_research("7800X3D", set(WARM)))
        self.assertEqual(len(steps), 1)
        self.assertEqual(len(steps[0]["pages"]), 3)
        self.assertTrue(all(page["goal"] == "search Reddit PC build posts" for page in steps[0]["pages"]))

    def test_warm_build_does_not_learn_inside_the_fan_out(self) -> None:
        steps = describe_steps(plan_build(resolve_profile("esports-1080p"), set(WARM)))
        self.assertTrue(all(step["phase"] != "learn" for step in steps))
        self.assertTrue(all(step.get("sequential") for step in steps if step["phase"] == "pdf"))
        route_batches = [step for step in steps if step["phase"] == "routes"]
        self.assertEqual(len(route_batches), 1)
        self.assertLessEqual(len(route_batches[0]["pages"]), 100)
        self.assertGreater(len(route_batches[0]["pages"]), 3)
        goals = {page["goal"] for page in route_batches[0]["pages"]}
        self.assertIn("search Dynacore products", goals)
        self.assertIn("search Amazon.sg", goals)
        self.assertIn("search Carousell listings", goals)


class StubClient:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def do(self, **kwargs):
        self.calls.append(kwargs)
        pages = kwargs.get("pages")
        if pages:
            return {
                "how": "pages",
                "ms": 12,
                "count": {"called": len(pages)},
                "pages": [
                    {"url": page["url"], "how": "called", "ms": 5, "ok": True, "data": {"echo": page["url"]}, "error": None}
                    for page in pages
                ],
                "fields": {},
            }
        return {"how": "learned", "result": {"ok": True, "data": {"text": "Price list\nRTX 5070 999"}, "ms": 7}}


class LiveShapeTests(unittest.TestCase):
    def test_executor_sends_cold_learns_then_one_batch_and_chunks_at_100(self) -> None:
        client = StubClient()
        execution = run_price(LiveSource(client), "RTX 5070", set())
        self.assertEqual(len(client.calls), 6)
        self.assertTrue(all(call["fields"] == ["*"] for call in client.calls))
        self.assertIsNone(client.calls[0].get("pages"))
        self.assertEqual(len(client.calls[3]["pages"]), 3)
        self.assertIn("dynacore", execution.learned)
        self.assertTrue(execution.offers)

    def test_pages_over_100_are_split(self) -> None:
        from pcbuild.engine import Step
        from pcbuild.models import Page

        pages = [
            Page(site="dynacore", url=f"https://dynacoretech.com/?q={index}", goal="search Dynacore products", query="x")
            for index in range(101)
        ]
        client = StubClient()
        LiveSource(client).execute([Step(op="pages", phase="routes", pages=pages, site="routes")])
        self.assertEqual([len(call["pages"]) for call in client.calls], [100, 1])


class FixtureReplayTests(unittest.TestCase):
    def test_price_reads_fixture_files_and_recorded_times(self) -> None:
        execution = run_price(FixtureSource(FixtureStore(FIXTURE)), "RTX 5070", set(WARM))
        prices = sorted(offer.price for offer in execution.offers if offer.price and offer.category == "gpu")
        self.assertIn(1098, prices)
        self.assertIn(1281, prices)
        recorded = [timing for timing in execution.timings if timing.recorded]
        self.assertTrue(any(timing.site == "carousell" and timing.ms == 4100 for timing in recorded))
        blob = json.dumps([timing.as_dict() for timing in execution.timings])
        self.assertNotIn("Content-Length", blob)


if __name__ == "__main__":
    unittest.main()
