"""Profile selection on hand-built offers and on the example fixture."""

from __future__ import annotations

import unittest
from pathlib import Path

from pcbuild.cli import WARM
from pcbuild.engine import FixtureSource, run_build
from pcbuild.fixture import FixtureStore
from pcbuild.models import Offer
from pcbuild.profiles import resolve_profile
from pcbuild.select import select_build

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "example-2026-12-03"


def offer(category: str, title: str, price: float, source: str, condition: str = "new", **kwargs) -> Offer:
    return Offer(category=category, title=title, price=price, source=source, condition=condition, **kwargs)


class SelectTests(unittest.TestCase):
    def test_rejects_short_ssd_weak_psu_and_used_cpu(self) -> None:
        profile = resolve_profile("esports-1080p")
        offers = [
            offer("ssd", "Kioxia Exceria Basic 512GB", 99, "Dynacore"),
            offer("ssd", "Kioxia Exceria Basic 1TB", 269, "Dynacore"),
            offer("psu", "Cooler Master MWE 650W", 99, "Dynacore"),
            offer("psu", "MSI MAG A850GL 850W", 169, "Dynacore"),
            offer("cpu", "Ryzen 7 7800X3D tray", 400, "Carousell", condition="used"),
            offer("cpu", "AMD Ryzen 7 7800X3D", 420, "Dynacore"),
            offer("ram", "Corsair Vengeance 32GB DDR5-6000 CL40", 400, "Dynacore"),
            offer("ram", "Corsair Vengeance RGB RS 32GB DDR5-6000 CL36", 659, "Infinity", uncertain=True),
        ]
        lines, _, _ = select_build(offers, 3000, profile)
        by_part = {line.part: line for line in lines}
        self.assertEqual(by_part["SSD"].price, 269)
        self.assertEqual(by_part["PSU"].price, 169)
        self.assertEqual(by_part["CPU"].price, 420)
        self.assertEqual(by_part["RAM"].price, 659)

    def test_ambiguous_pdf_price_is_not_chosen(self) -> None:
        profile = resolve_profile("general")
        offers = [
            offer(
                "motherboard",
                "ASUS TUF GAMING B650M-E WIFI",
                None,
                "Fuwell",
                ambiguous=True,
                uncertain=True,
            ),
            offer("motherboard", "ASUS TUF Gaming B650-E WIFI", 289, "Dynacore"),
        ]
        # Price None is already ineligible. A priced but ambiguous row must also lose.
        offers.append(
            offer("motherboard", "ASUS TUF Gaming B650-E WIFI", 100, "Fuwell", ambiguous=True, uncertain=True)
        )
        lines, _, _ = select_build(offers, 3000, profile)
        self.assertEqual(lines[0].source, "Dynacore")
        self.assertEqual(lines[0].price, 289)


class FixtureBuildTests(unittest.TestCase):
    def build(self, profile: str, budget: float):
        store = FixtureStore(FIXTURE)
        return run_build(
            FixtureSource(store),
            profile,
            budget,
            set(WARM),
            example_label=store.example_label(),
            example_note=store.example_note(),
        )

    def test_esports_matches_the_reference_totals(self) -> None:
        result = self.build("overwatch", 3000)
        by_part = {line.part: line for line in result.lines}
        self.assertEqual(by_part["CPU"].pick, "AMD Ryzen 7 7800X3D")
        self.assertEqual(by_part["CPU"].price, 420)
        self.assertEqual(by_part["CPU"].source, "Dynacore")
        self.assertEqual(by_part["Motherboard"].price, 289)
        self.assertEqual(by_part["Motherboard"].source, "Dynacore")
        self.assertEqual(by_part["RAM"].price, 659)
        self.assertEqual(by_part["RAM"].source, "Infinity")
        self.assertEqual(by_part["SSD"].price, 269)
        self.assertEqual(by_part["PSU"].price, 169)
        self.assertEqual(by_part["GPU"].price, 1098)
        self.assertEqual(by_part["GPU"].condition, "used")
        self.assertEqual(by_part["GPU"].source, "Carousell")
        self.assertEqual(result.totals["used_gpu"], 2904)
        self.assertEqual(result.totals["new_gpu"], 3087)
        self.assertLessEqual(result.totals["shown"], 3000)
        self.assertGreater(result.totals["new_gpu"], 3000)
        self.assertTrue(result.titles_only)
        self.assertEqual(result.example_label, "Example from 3 Dec 2026")
        ram_alts = [offer.price for offer in result.alternatives["ram"]]
        self.assertIn(709, ram_alts)
        self.assertIn(759, ram_alts)
        gpu_alts = [offer.price for offer in result.alternatives["gpu"]]
        self.assertIn(1588, gpu_alts)
        self.assertTrue(any("pdftotext" in note for note in result.caveats))
        self.assertTrue(any("titles only" in note.lower() or "Titles only" in note for note in result.caveats))

    def test_general_picks_the_cheaper_cpu_and_accepts_cl40(self) -> None:
        result = self.build("general", 3000)
        by_part = {line.part: line for line in result.lines}
        self.assertEqual(by_part["CPU"].price, 199)
        self.assertIn("7600", by_part["CPU"].pick)
        self.assertEqual(by_part["RAM"].price, 400)
        self.assertEqual(by_part["PSU"].price, 99)

    def test_1440p_wants_cl30_and_an_850w_psu(self) -> None:
        result = self.build("1440p", 4000)
        by_part = {line.part: line for line in result.lines}
        self.assertEqual(by_part["RAM"].price, 709)
        self.assertIn("T-Create", by_part["RAM"].pick)
        self.assertEqual(by_part["PSU"].price, 169)
        self.assertEqual(by_part["CPU"].price, 420)
        self.assertEqual(result.totals["shown"], 2954)


if __name__ == "__main__":
    unittest.main()
