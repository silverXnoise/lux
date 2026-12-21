"""Command-line entry point. Grows into the show runner in issue #7."""

from __future__ import annotations

import argparse

from lux import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="lux", description="Lux show runner")
    parser.add_argument("--version", action="version", version=f"lux {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    build_parser().parse_args(argv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
