"""Lowest price that still meets the profile. Case and cooler are not chosen."""

from __future__ import annotations

from pcbuild.match import (
    is_complete_system,
    is_ddr5,
    is_laptop_memory,
    psu_watts,
    ram_cl,
    ram_gb,
    ram_speed,
    ssd_gb,
    title_matches,
)
from pcbuild.models import BuildLine, Offer
from pcbuild.profiles import Profile

PART_ORDER = ("cpu", "motherboard", "ram", "ssd", "psu", "gpu")
PART_LABEL = {
    "cpu": "CPU",
    "motherboard": "Motherboard",
    "ram": "RAM",
    "ssd": "SSD",
    "psu": "PSU",
    "gpu": "GPU",
}


def select_build(
    offers: list[Offer], budget: float, profile: Profile
) -> tuple[list[BuildLine], dict[str, list[Offer]], dict[str, float | None]]:
    grouped: dict[str, list[Offer]] = {part: [] for part in PART_ORDER}
    for offer in offers:
        if offer.category in grouped:
            grouped[offer.category].append(offer)

    lines: list[BuildLine] = []
    alternatives: dict[str, list[Offer]] = {}
    for part in PART_ORDER:
        eligible = _eligible(grouped[part], profile, part)
        pool = _preferred(eligible, profile, part)
        pick = _cheapest(pool)
        alternatives[part] = [
            offer for offer in _by_price(eligible) if pick is None or offer.key() != pick.key()
        ][:4]
        if pick is None or pick.price is None:
            continue
        lines.append(_line(part, pick))

    base = sum(line.price for line in lines if line.part != "GPU")
    gpu_pool = _preferred(_eligible(grouped["gpu"], profile, "gpu"), profile, "gpu")
    new_gpu = _cheapest([offer for offer in gpu_pool if offer.condition == "new"])
    used_gpu = _cheapest([offer for offer in gpu_pool if offer.condition == "used"])
    totals: dict[str, float | None] = {
        "shown": round(sum(line.price for line in lines), 2) if lines else 0.0,
        "parts_without_gpu": round(base, 2),
        "new_gpu": None if new_gpu is None or new_gpu.price is None else round(base + new_gpu.price, 2),
        "used_gpu": None if used_gpu is None or used_gpu.price is None else round(base + used_gpu.price, 2),
        "budget": float(budget),
    }
    return lines, alternatives, totals


def _eligible(offers: list[Offer], profile: Profile, part: str) -> list[Offer]:
    usable = [
        offer
        for offer in offers
        if offer.price is not None and not offer.ambiguous and _meets(offer, profile, part)
    ]
    if part != "gpu" or not profile.gpu_allow_used:
        usable = [offer for offer in usable if offer.condition != "used"]
    return usable


def _preferred(offers: list[Offer], profile: Profile, part: str) -> list[Offer]:
    prefer = profile.cpu_prefer if part == "cpu" else profile.gpu_prefer if part == "gpu" else ()
    if not prefer:
        return offers
    chosen = [offer for offer in offers if any(title_matches(offer.title, name) for name in prefer)]
    return chosen or offers


def _meets(offer: Offer, profile: Profile, part: str) -> bool:
    title = offer.title
    if part in {"cpu", "gpu", "motherboard"} and is_complete_system(title):
        return False
    if part == "ram":
        if is_laptop_memory(title):
            return False
        gb = ram_gb(title)
        speed = ram_speed(title)
        cl = ram_cl(title)
        if gb is None or gb < profile.ram_min_gb:
            return False
        if not is_ddr5(title):
            return False
        if speed is not None and speed < profile.ram_speed:
            return False
        if cl is not None and profile.ram_cl_max is not None and cl > profile.ram_cl_max:
            return False
        return True
    if part == "ssd":
        gb = ssd_gb(title)
        return gb is not None and gb >= profile.ssd_min_gb
    if part == "psu":
        watts = psu_watts(title)
        return watts is not None and watts >= profile.psu_min_w
    if part == "gpu" and not profile.gpu_allow_used and offer.condition == "used":
        return False
    return True


def _cheapest(offers: list[Offer]) -> Offer | None:
    ordered = _by_price(offers)
    return ordered[0] if ordered else None


def _by_price(offers: list[Offer]) -> list[Offer]:
    return sorted(
        offers,
        key=lambda offer: (
            offer.price if offer.price is not None else 1e18,
            offer.uncertain,
            offer.condition != "new",
            offer.title,
        ),
    )


def _line(part: str, offer: Offer) -> BuildLine:
    assert offer.price is not None
    return BuildLine(
        part=PART_LABEL[part],
        pick=offer.title,
        price=offer.price,
        source=offer.source,
        condition=offer.condition,
        url=offer.url,
        uncertain=offer.uncertain,
        note=offer.note,
        list_date=offer.list_date,
    )
