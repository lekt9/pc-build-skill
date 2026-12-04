"""Command line. Live calls go through `unb mcp --agent first`."""

from __future__ import annotations

import argparse
import json
import shlex
import sys
from pathlib import Path

from pcbuild.engine import (
    FixtureSource,
    LiveSource,
    describe_steps,
    load_learned,
    plan_build,
    plan_learn,
    plan_price,
    plan_research,
    run_build,
    run_learn,
    run_price,
    run_research,
    save_learned,
)
from pcbuild.fixture import FixtureStore
from pcbuild.mcp import UnbrowseError
from pcbuild.profiles import resolve_profile
from pcbuild.render import render_build, render_learn, render_price, render_research

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FIXTURE = ROOT / "fixtures" / "example-2026-12-03"
DEFAULT_MCP = "unb mcp --agent first"
WARM = {
    "dynacore",
    "amazon_sg",
    "carousell",
    "reddit:buildapc",
    "reddit:buildapcsales",
    "reddit:hardware",
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pcbuild",
        description="PC Build Skill: best-value PC builds in seconds.",
        epilog="Powered by Unbrowse (unbrowse.ai).",
    )
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="Print JSON instead of Markdown")
    common.add_argument("--fixture", type=Path, help="Recorded payloads. No Unbrowse process is started")
    common.add_argument(
        "--mcp-cmd",
        default=DEFAULT_MCP,
        help="MCP stdio server (default: unb mcp --agent first)",
    )
    common.add_argument(
        "--state",
        type=Path,
        default=Path(".pcbuild/learned.json"),
        help="Sites already learned, so price can replay them in one pages batch",
    )
    common.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the unbrowse_do calls and do not start MCP",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    learn = sub.add_parser("learn", parents=[common], help="Learn each site once, one at a time")
    learn.add_argument(
        "--sites",
        default="",
        help="Comma list: dynacore,reddit,amazon_sg,carousell,infinity,fuwell",
    )

    price = sub.add_parser("price", parents=[common], help="Lowest offers for one query")
    price.add_argument("query")
    price.add_argument("--sites", default="", help="Comma list. Default is the shops plus the two PDF lists")

    research = sub.add_parser("research", parents=[common], help="Search Reddit build subs")
    research.add_argument("query")

    build = sub.add_parser("build", parents=[common], help="Pick a build for a profile and budget")
    build.add_argument("--profile", required=True)
    build.add_argument("--budget", required=True, type=float)

    demo = sub.add_parser("demo", parents=[common], help="Replay the 3 Dec 2026 example fixture")
    demo.add_argument("--profile", default="esports-1080p")
    demo.add_argument("--budget", default=3000, type=float)

    args = parser.parse_args(argv)
    try:
        if args.command == "demo" and args.fixture is None:
            args.fixture = DEFAULT_FIXTURE
        return _run(args)
    except (UnbrowseError, KeyError, FileNotFoundError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def _run(args: argparse.Namespace) -> int:
    sites = _sites(args.sites) if getattr(args, "sites", None) else None
    if args.command == "learn":
        steps = plan_learn(sites or ["dynacore", "reddit", "amazon_sg", "carousell", "infinity", "fuwell"])
    elif args.command == "price":
        learned = _learned(args)
        steps = plan_price(args.query, learned, sites)
    elif args.command == "research":
        steps = plan_research(args.query, _learned(args))
    elif args.command == "demo":
        steps = plan_build(resolve_profile(args.profile), set(WARM))
    else:
        steps = plan_build(resolve_profile(args.profile), _learned(args))

    if args.dry_run:
        json.dump(describe_steps(steps), sys.stdout, indent=2)
        sys.stdout.write("\n")
        return 0

    if args.fixture is not None:
        store = FixtureStore(args.fixture)
        source = FixtureSource(store)
        # A fixture is a warm replay. Cold learns are what `learn` and `--dry-run` show.
        learned = set() if args.command == "learn" else set(WARM)
        return _emit_fixture(args, source, store, learned)

    learned = load_learned(args.state)
    command = shlex.split(args.mcp_cmd)
    with LiveSourceClient(command) as source:
        return _emit_live(args, source, learned, sites)


class LiveSourceClient:
    def __init__(self, command: list[str]):
        from pcbuild.mcp import UnbrowseClient

        self.client = UnbrowseClient(command)

    def __enter__(self) -> LiveSource:
        self.client.start()
        return LiveSource(self.client)

    def __exit__(self, *exc: object) -> None:
        self.client.close()


def _emit_fixture(args: argparse.Namespace, source: FixtureSource, store: FixtureStore, learned: set[str]) -> int:
    if args.command in {"build", "demo"}:
        result = run_build(
            source,
            args.profile,
            args.budget,
            learned,
            example_label=store.example_label(),
            example_note=store.example_note(),
        )
        sys.stdout.write(render_build(result, as_json=args.json))
        return 0
    if args.command == "price":
        execution = run_price(source, args.query, learned, _sites(args.sites) if args.sites else None)
        sys.stdout.write(render_price(execution, args.query, as_json=args.json))
        return 0
    if args.command == "research":
        execution = run_research(source, args.query, learned)
        sys.stdout.write(render_research(execution, args.query, as_json=args.json))
        return 0
    execution = run_learn(source, _sites(args.sites) if args.sites else None)
    sys.stdout.write(render_learn(execution, as_json=args.json))
    return 0


def _emit_live(args: argparse.Namespace, source: LiveSource, learned: set[str], sites: list[str] | None) -> int:
    if args.command in {"build", "demo"}:
        result = run_build(source, args.profile, args.budget, learned)
        save_learned(args.state, learned | set(result.learned))
        sys.stdout.write(render_build(result, as_json=args.json))
        return 0
    if args.command == "price":
        execution = run_price(source, args.query, learned, sites)
    elif args.command == "research":
        execution = run_research(source, args.query, learned)
    else:
        execution = run_learn(source, sites)
    save_learned(args.state, learned | set(execution.learned))
    if args.command == "price":
        sys.stdout.write(render_price(execution, args.query, as_json=args.json))
    elif args.command == "research":
        sys.stdout.write(render_research(execution, args.query, as_json=args.json))
    else:
        sys.stdout.write(render_learn(execution, as_json=args.json))
    return 0


def _learned(args: argparse.Namespace) -> set[str]:
    if args.fixture is not None or args.dry_run:
        if args.command == "demo":
            return set(WARM)
        return load_learned(args.state) if args.state.is_file() else set()
    return load_learned(args.state)


def _sites(text: str) -> list[str] | None:
    if not text:
        return None
    return [part.strip() for part in text.split(",") if part.strip()]
