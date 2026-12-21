"""Show runner: wires a show's clock, devices and mappings onto the bus."""

from __future__ import annotations

import asyncio
from typing import Any

from lux import expr, log
from lux.adapters import Supervisor
from lux.adapters.base import create
from lux.bus import Bus, Event
from lux.clock import Clock
from lux.show import Mapping, Show

_log = log.get("runner")


def context_for(event: Event) -> dict[str, Any]:
    """Names available to mapping expressions."""
    args = list(event.args)
    parts = event.parts
    ctx: dict[str, Any] = {"args": args, "n": len(args)}
    for i, a in enumerate(args[:8]):
        ctx[f"a{i}"] = a
    if args:
        ctx["value"] = args[0]
        ctx["velocity"] = args[0]
    last = parts[-1] if parts else ""
    ctx["last"] = int(last) if last.lstrip("-").isdigit() else 0
    ctx["note"] = ctx["last"]
    return ctx


class MappingEngine:
    def __init__(self, bus: Bus, mappings: list[Mapping]) -> None:
        self.bus = bus
        self.mappings = mappings
        self.fired = 0
        self.errors = 0

    def handle(self, mapping: Mapping, event: Event) -> None:
        ctx = context_for(event)
        try:
            if mapping.when and not expr.evaluate(mapping.when, ctx):
                return
            origin = event.origin_ns or event.ts_ns
            for action in mapping.actions:
                args = tuple(expr.evaluate(a, ctx) for a in action.args)
                self.bus.publish(Event(action.address, args, source="mapping", origin_ns=origin))
            self.fired += 1
        except Exception as e:
            self.errors += 1
            _log.warning(
                "mapping failed", extra=log.fields(on=mapping.on, event=event.address, error=str(e))
            )

    async def run_one(self, mapping: Mapping) -> None:
        sub = self.bus.subscribe(mapping.on, name=f"map:{mapping.on}")
        try:
            async for event in sub:
                self.handle(mapping, event)
        finally:
            sub.close()


class Runner:
    def __init__(self, show: Show, bus: Bus | None = None) -> None:
        self.show = show
        self.bus = bus or Bus()
        self.clock = Clock(self.bus, bpm=show.bpm, beats_per_bar=show.beats_per_bar)
        self.supervisor = Supervisor()
        self.engine = MappingEngine(self.bus, show.mappings)
        self.adapters = {n: create(n, cfg, self.bus) for n, cfg in show.devices.items()}
        self._tasks: list[asyncio.Task[Any]] = []

    async def start(self) -> None:
        _log.info(
            "show starting",
            extra=log.fields(show=self.show.name, devices=list(self.adapters), bpm=self.show.bpm),
        )
        for m in self.show.mappings:
            self._tasks.append(asyncio.create_task(self.engine.run_one(m)))
        for adapter in self.adapters.values():
            if self.show.clock_source == adapter.name and hasattr(adapter, "follow_clock"):
                adapter.follow_clock(self.clock)
            self.supervisor.start(adapter)
        if self.show.clock_source == "internal":
            self._tasks.append(asyncio.create_task(self.clock.run()))
            if self.show.autostart:
                self.clock.start()
        await asyncio.sleep(0)  # let subscriptions register

    async def stop(self) -> None:
        stats = self.bus.stats()
        self.clock.stop()
        await self.supervisor.stop()
        for t in self._tasks:
            t.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        _log.info(
            "show stopped",
            extra=log.fields(fired=self.engine.fired, errors=self.engine.errors, **stats),
        )

    async def run(self, duration: float | None = None) -> None:
        await self.start()
        try:
            if duration is None:
                await asyncio.Event().wait()
            else:
                await asyncio.sleep(duration)
        finally:
            await self.stop()
