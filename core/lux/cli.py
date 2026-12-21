"""``lux`` command line: validate and run show files (issue #7)."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import sys

from lux import __version__, log
from lux.show import ShowError, load


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="lux", description="Lux show runner")
    p.add_argument("--version", action="version", version=f"lux {__version__}")
    p.add_argument("--log-level", default="info", choices=["debug", "info", "warning", "error"])
    p.add_argument("--log-format", default="text", choices=["text", "json"])
    sub = p.add_subparsers(dest="cmd")

    v = sub.add_parser("validate", help="check a show file without running it")
    v.add_argument("show")

    r = sub.add_parser("run", help="run a show file")
    r.add_argument("show")
    r.add_argument("--duration", type=float, help="stop after N seconds (default: until Ctrl-C)")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    log.setup(args.log_level, args.log_format)
    if args.cmd is None:
        parser.print_help()
        return 0
    try:
        show = load(args.show)
    except (ShowError, OSError) as e:
        print(f"lux: {e}", file=sys.stderr)
        return 2
    if args.cmd == "validate":
        print(f"ok: {show.name} ({len(show.devices)} devices, {len(show.mappings)} mappings)")
        return 0

    from lux.runner import Runner

    try:
        runner = Runner(show)
    except ValueError as e:
        print(f"lux: {e}", file=sys.stderr)
        return 2
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(runner.run(args.duration))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
