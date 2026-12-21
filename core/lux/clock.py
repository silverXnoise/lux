"""Master clock (issue #5).

The clock counts MIDI-style ticks (24 per quarter note by default) and publishes
them on the bus:

- ``/clock/tick   <ticks>``          every tick
- ``/clock/beat   <beat> <bar> <beat_in_bar>`` on each quarter note
- ``/clock/bar    <bar>``            on each downbeat
- ``/clock/start``, ``/clock/stop``, ``/clock/continue``
- ``/clock/tempo  <bpm>``            when the tempo changes

Two sources drive it:

- **internal**: :meth:`Clock.run` schedules ticks from a fixed start time, so
  rounding and scheduler latency never accumulate into drift;
- **external MIDI clock**: :class:`MidiClockIn` parses incoming realtime bytes
  and calls :meth:`Clock.tick`, estimating tempo from tick intervals.

:class:`MidiClockOut` turns clock events back into MIDI realtime bytes for any
sender (the MIDI adapter in issue #6 supplies the port).
"""

from __future__ import annotations

import asyncio
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from lux.bus import Bus, Event

PPQ = 24

MIDI_CLOCK = 0xF8
MIDI_START = 0xFA
MIDI_CONTINUE = 0xFB
MIDI_STOP = 0xFC
MIDI_SPP = 0xF2


@dataclass(frozen=True, slots=True)
class Position:
    """Musical position derived from a tick count. Bars and beats are 0-based."""

    ticks: int
    ppq: int = PPQ
    beats_per_bar: int = 4

    @property
    def beats(self) -> float:
        return self.ticks / self.ppq

    @property
    def beat(self) -> int:
        return self.ticks // self.ppq

    @property
    def bar(self) -> int:
        return self.beat // self.beats_per_bar

    @property
    def beat_in_bar(self) -> int:
        return self.beat % self.beats_per_bar

    @property
    def phase(self) -> float:
        """Fraction of the current beat elapsed, 0.0–1.0."""
        return (self.ticks % self.ppq) / self.ppq

    def __str__(self) -> str:
        return f"{self.bar + 1}.{self.beat_in_bar + 1}.{self.ticks % self.ppq:02d}"


class Clock:
    def __init__(
        self,
        bus: Bus,
        bpm: float = 120.0,
        ppq: int = PPQ,
        beats_per_bar: int = 4,
        now_ns: Callable[[], int] = time.perf_counter_ns,
    ) -> None:
        if bpm <= 0:
            raise ValueError("bpm must be positive")
        self.bus = bus
        self.ppq = ppq
        self.beats_per_bar = beats_per_bar
        self._bpm = float(bpm)
        self._now = now_ns
        self.ticks = 0
        self.running = False
        self.last_tick_ns: int | None = None
        self._wake = asyncio.Event()

    # -- tempo -------------------------------------------------------------
    @property
    def bpm(self) -> float:
        return self._bpm

    @bpm.setter
    def bpm(self, value: float) -> None:
        if value <= 0:
            raise ValueError("bpm must be positive")
        if abs(value - self._bpm) > 1e-6:
            self._bpm = float(value)
            self._emit("/clock/tempo", self._bpm)
            self._wake.set()

    @property
    def tick_ns(self) -> float:
        return 60e9 / (self._bpm * self.ppq)

    @property
    def position(self) -> Position:
        return Position(self.ticks, self.ppq, self.beats_per_bar)

    # -- transport ---------------------------------------------------------
    def start(self) -> None:
        """Start from the top (bar 1)."""
        self.ticks = 0
        self.running = True
        self._emit("/clock/start")
        self._wake.set()

    def stop(self) -> None:
        self.running = False
        self._emit("/clock/stop")
        self._wake.set()

    def resume(self) -> None:
        self.running = True
        self._emit("/clock/continue")
        self._wake.set()

    def locate(self, ticks: int) -> None:
        self.ticks = max(0, int(ticks))

    def tick(self) -> None:
        """Advance one tick and publish. Called by the internal loop or an external source."""
        if not self.running:
            return
        self.last_tick_ns = self._now()
        pos = self.position
        self._emit("/clock/tick", pos.ticks)
        if pos.ticks % self.ppq == 0:
            self._emit("/clock/beat", pos.beat, pos.bar, pos.beat_in_bar)
            if pos.beat_in_bar == 0:
                self._emit("/clock/bar", pos.bar)
        self.ticks += 1

    # -- internal source ---------------------------------------------------
    async def run(self) -> None:
        """Drive the clock from its internal tempo until cancelled."""
        while True:
            if not self.running:
                self._wake.clear()
                await self._wake.wait()
                continue
            origin_ns = self._now()
            origin_ticks = self.ticks
            bpm = self._bpm
            self._wake.clear()
            while self.running and bpm == self._bpm and not self._wake.is_set():
                target = origin_ns + (self.ticks - origin_ticks) * self.tick_ns
                delay = (target - self._now()) / 1e9
                if delay > 0:
                    try:
                        await asyncio.wait_for(self._wake.wait(), delay)
                        break  # transport or tempo changed: re-anchor
                    except TimeoutError:
                        pass
                self.tick()

    def _emit(self, address: str, *args: object) -> None:
        self.bus.publish(Event(address, args, ts_ns=self._now(), source="clock"))


class MidiClockIn:
    """Follow an external MIDI clock: feed it raw realtime status bytes."""

    def __init__(self, clock: Clock, window: int = 24, now_ns: Callable[[], int] | None = None):
        self.clock = clock
        self._now = now_ns or clock._now
        self._intervals: deque[int] = deque(maxlen=window)
        self._last_ns: int | None = None

    def feed(self, status: int, data: bytes | tuple[int, ...] = ()) -> None:
        if status == MIDI_CLOCK:
            now = self._now()
            if self._last_ns is not None:
                self._intervals.append(now - self._last_ns)
                if len(self._intervals) >= 6:
                    avg = sum(self._intervals) / len(self._intervals)
                    bpm = 60e9 / (avg * self.clock.ppq)
                    if abs(bpm - self.clock.bpm) > 0.05:
                        self.clock.bpm = round(bpm, 2)
            self._last_ns = now
            self.clock.tick()
        elif status == MIDI_START:
            self._reset()
            self.clock.start()
        elif status == MIDI_CONTINUE:
            self._reset()
            self.clock.resume()
        elif status == MIDI_STOP:
            self.clock.stop()
        elif status == MIDI_SPP and len(data) >= 2:
            sixteenths = data[0] | (data[1] << 7)
            self.clock.locate(sixteenths * (self.clock.ppq // 4))

    def _reset(self) -> None:
        self._intervals.clear()
        self._last_ns = None


class MidiClockOut:
    """Translate clock bus events into MIDI realtime bytes for ``send``."""

    def __init__(self, bus: Bus, send: Callable[[list[int]], None]) -> None:
        self.send = send
        self.sub = bus.subscribe("/clock/{tick,start,stop,continue}", name="midi-clock-out")

    def handle(self, event: Event) -> None:
        kind = event.address.rsplit("/", 1)[-1]
        if kind == "tick":
            self.send([MIDI_CLOCK])
        elif kind == "start":
            self.send([MIDI_START])
        elif kind == "stop":
            self.send([MIDI_STOP])
        elif kind == "continue":
            self.send([MIDI_CONTINUE])

    async def run(self) -> None:
        async for event in self.sub:
            self.handle(event)
