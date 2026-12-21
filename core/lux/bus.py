"""In-process event bus (ADR 0002).

Every message is an :class:`Event` with an OSC-style address. Subscribers
register OSC address patterns and read from their own bounded queue. Publishing
never blocks: if a subscriber's queue is full, its oldest event is dropped and
counted, so one stuck adapter can't stall the clock or other adapters.
"""

from __future__ import annotations

import asyncio
import re
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any


@dataclass(frozen=True, slots=True)
class Event:
    address: str
    args: tuple[Any, ...] = ()
    ts_ns: int = field(default_factory=time.perf_counter_ns)
    source: str = ""
    #: ``ts_ns`` of the input event that caused this one, for end-to-end latency.
    origin_ns: int | None = None

    @property
    def latency_ms(self) -> float | None:
        """Milliseconds from the originating input to now, if known."""
        if self.origin_ns is None:
            return None
        return (time.perf_counter_ns() - self.origin_ns) / 1e6

    @property
    def parts(self) -> list[str]:
        return self.address.strip("/").split("/")


@lru_cache(maxsize=1024)
def compile_pattern(pattern: str) -> re.Pattern[str]:
    """Compile an OSC 1.0 address pattern to a regex.

    Supports ``*`` and ``?`` (within one path segment), ``[abc]``, ``[a-z]``,
    ``[!abc]`` and ``{foo,bar}``. As a Lux extension, a trailing ``/...`` matches
    any number of further segments, e.g. ``/midi/...``.
    """
    out = ["^"]
    i = 0
    n = len(pattern)
    while i < n:
        c = pattern[i]
        if pattern.startswith("/...", i) and i + 4 == n:
            out.append("(?:/.*)?")
            i += 4
            continue
        if c == "*":
            out.append("[^/]*")
        elif c == "?":
            out.append("[^/]")
        elif c == "[":
            j = pattern.index("]", i)
            body = pattern[i + 1 : j]
            if body.startswith("!"):
                body = "^" + body[1:]
            out.append(f"[{body}]")
            i = j
        elif c == "{":
            j = pattern.index("}", i)
            alts = pattern[i + 1 : j].split(",")
            out.append("(?:" + "|".join(re.escape(a) for a in alts) + ")")
            i = j
        else:
            out.append(re.escape(c))
        i += 1
    out.append("$")
    return re.compile("".join(out))


class Subscription:
    """A pattern subscription with its own bounded queue."""

    def __init__(self, bus: Bus, pattern: str, maxsize: int, name: str) -> None:
        self.bus = bus
        self.pattern = pattern
        self.name = name or pattern
        self._regex = compile_pattern(pattern)
        self.queue: asyncio.Queue[Event] = asyncio.Queue(maxsize=maxsize)
        self.dropped = 0

    def matches(self, address: str) -> bool:
        return self._regex.match(address) is not None

    def _offer(self, event: Event) -> None:
        try:
            self.queue.put_nowait(event)
        except asyncio.QueueFull:
            self.queue.get_nowait()
            self.dropped += 1
            self.queue.put_nowait(event)

    async def get(self) -> Event:
        return await self.queue.get()

    def get_nowait(self) -> Event:
        return self.queue.get_nowait()

    def close(self) -> None:
        self.bus.unsubscribe(self)

    def __aiter__(self) -> AsyncIterator[Event]:
        return self

    async def __anext__(self) -> Event:
        return await self.queue.get()


class Bus:
    def __init__(self) -> None:
        self._subs: list[Subscription] = []
        self.published = 0

    def subscribe(self, pattern: str, maxsize: int = 1024, name: str = "") -> Subscription:
        sub = Subscription(self, pattern, maxsize, name)
        self._subs.append(sub)
        return sub

    def unsubscribe(self, sub: Subscription) -> None:
        if sub in self._subs:
            self._subs.remove(sub)

    def publish(self, event: Event) -> int:
        """Deliver ``event`` to every matching subscriber. Returns the match count."""
        self.published += 1
        n = 0
        for sub in self._subs:
            if sub.matches(event.address):
                sub._offer(event)
                n += 1
        return n

    def emit(self, address: str, *args: Any, source: str = "") -> int:
        return self.publish(Event(address, args, source=source))

    def stats(self) -> dict[str, Any]:
        return {
            "published": self.published,
            "subscribers": {
                s.name: {"queued": s.queue.qsize(), "dropped": s.dropped} for s in self._subs
            },
        }
