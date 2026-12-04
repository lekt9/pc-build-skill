"""Recorded payloads. Tests and `demo` never open a socket."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class FixtureStore:
    def __init__(self, root: Path):
        self.root = Path(root)
        manifest_path = self.root / "manifest.json"
        self.manifest: dict[str, Any] = {}
        if manifest_path.is_file():
            self.manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    def timings_ms(self) -> dict[str, int]:
        raw = self.manifest.get("timings_ms") or {}
        return {str(key): int(value) for key, value in raw.items()}

    def example_label(self) -> str | None:
        label = self.manifest.get("example_label")
        return str(label) if label else None

    def example_note(self) -> str | None:
        note = self.manifest.get("example_note")
        return str(note) if note else None

    def timing_note(self) -> str | None:
        note = self.manifest.get("timing_note")
        return str(note) if note else None

    def load(self, site: str) -> Any:
        json_path = self.root / f"{site}.json"
        text_path = self.root / f"{site}.txt"
        if json_path.is_file():
            return json.loads(json_path.read_text(encoding="utf-8"))
        if text_path.is_file():
            return text_path.read_text(encoding="utf-8")
        raise FileNotFoundError(f"No fixture for {site} in {self.root}")
