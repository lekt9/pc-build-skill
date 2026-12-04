"""Use-case profiles. The pick is the lowest price that meets the profile."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Profile:
    id: str
    label: str
    aliases: tuple[str, ...]
    cpu_prefer: tuple[str, ...]
    gpu_prefer: tuple[str, ...]
    gpu_allow_used: bool
    ram_min_gb: int
    ram_speed: int
    ram_cl_max: int | None
    ssd_min_gb: int
    psu_min_w: int
    research_query: str
    searches: dict[str, tuple[str, ...]]


PROFILES: dict[str, Profile] = {
    "general": Profile(
        id="general",
        label="General use",
        aliases=("general",),
        cpu_prefer=("7600", "7500F", "7700"),
        gpu_prefer=("RTX 5070", "RX 9060", "RX 9070"),
        gpu_allow_used=True,
        ram_min_gb=32,
        ram_speed=6000,
        ram_cl_max=40,
        ssd_min_gb=1000,
        psu_min_w=650,
        research_query="best value AM5 build 7600 32GB DDR5",
        searches={
            "cpu": ("Ryzen 5 7600", "Ryzen 7 7800X3D"),
            "motherboard": ("TUF B650-E WIFI",),
            "ram": ("DDR5-6000 32GB", "Vengeance RGB RS"),
            "ssd": ("Kioxia Exceria Basic 1TB",),
            "psu": ("650W", "MAG A850GL"),
            "gpu": ("RTX 5070", "RX 9070 XT"),
        },
    ),
    "esports-1080p": Profile(
        id="esports-1080p",
        label="Overwatch / esports 1080p 240Hz",
        aliases=("overwatch", "esports", "1080p", "1080p-240", "esports-1080p"),
        cpu_prefer=("7800X3D", "9800X3D", "7600X3D"),
        gpu_prefer=("RTX 5070", "RTX 5060 Ti", "RX 9070"),
        gpu_allow_used=True,
        ram_min_gb=32,
        ram_speed=6000,
        ram_cl_max=36,
        ssd_min_gb=1000,
        psu_min_w=750,
        research_query="7800X3D esports 1080p 240Hz",
        searches={
            "cpu": ("Ryzen 7 7800X3D", "Ryzen 7 9800X3D"),
            "motherboard": ("TUF B650-E WIFI", "B650M-E"),
            "ram": ("Vengeance RGB RS", "T-Create Expert", "KingBank KRRB", "DDR5-6000 32GB"),
            "ssd": ("Kioxia Exceria Basic 1TB",),
            "psu": ("MAG A850GL", "650W"),
            "gpu": ("RTX 5070", "RX 9070 XT"),
        },
    ),
    "1440p-high-fps": Profile(
        id="1440p-high-fps",
        label="1440p high-fps",
        aliases=("1440p", "1440p-high-fps", "high-fps"),
        cpu_prefer=("7800X3D", "9800X3D", "9700X"),
        gpu_prefer=("RTX 5070", "RTX 5070 Ti", "RX 9070 XT"),
        gpu_allow_used=True,
        ram_min_gb=32,
        ram_speed=6000,
        ram_cl_max=30,
        ssd_min_gb=1000,
        psu_min_w=850,
        research_query="1440p high fps 7800X3D 9070 XT",
        searches={
            "cpu": ("Ryzen 7 7800X3D",),
            "motherboard": ("TUF B650-E WIFI",),
            "ram": ("T-Create Expert", "KingBank KRRB", "Vengeance RGB RS", "DDR5-6000 32GB"),
            "ssd": ("Kioxia Exceria Basic 1TB",),
            "psu": ("MAG A850GL", "650W"),
            "gpu": ("RTX 5070", "RX 9070 XT"),
        },
    ),
}


def resolve_profile(name: str) -> Profile:
    key = name.strip().casefold()
    for profile in PROFILES.values():
        if key in {alias.casefold() for alias in profile.aliases}:
            return profile
    known = ", ".join(sorted(PROFILES))
    raise KeyError(f"Unknown profile {name!r}. Known: {known}")
