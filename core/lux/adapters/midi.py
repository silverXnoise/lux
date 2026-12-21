"""``adapter: midi`` — MIDI in/out through mido + python-rtmidi.

Config::

    pads: { adapter: midi, port: "Push 2", direction: both, send_clock: false }

``port`` matches the first port whose name contains it (case-insensitive).

Inputs publish (channels are 1–16):

- ``/midi/in/<dev>/note/<n>  velocity channel``  (note-off → velocity 0)
- ``/midi/in/<dev>/cc/<n>    value channel``
- ``/midi/in/<dev>/pc        program channel``
- ``/midi/in/<dev>/pitch     value channel``    (-8192…8191)
- ``/midi/in/<dev>/aftertouch value channel``

Outputs: publish the same shapes to ``/midi/out/<dev>/...`` (channel optional,
default 1). With ``send_clock: true`` the master clock is sent to this port; if
the show's ``clock.source`` names this device, Lux follows its MIDI clock.
"""

from __future__ import annotations

import asyncio
from typing import Any

from lux.adapters.base import Adapter, register
from lux.bus import Event
from lux.clock import (
    MIDI_CLOCK,
    MIDI_CONTINUE,
    MIDI_SPP,
    MIDI_START,
    MIDI_STOP,
    Clock,
    MidiClockIn,
    MidiClockOut,
)

_REALTIME = {"clock": MIDI_CLOCK, "start": MIDI_START, "continue": MIDI_CONTINUE, "stop": MIDI_STOP}


def message_to_event(device: str, msg: Any) -> Event | None:
    """Translate a mido message into a bus event (``None`` for unmapped types)."""
    base = f"/midi/in/{device}"
    t = msg.type
    ch = getattr(msg, "channel", 0) + 1
    if t == "note_on":
        return Event(f"{base}/note/{msg.note}", (msg.velocity, ch), source=device)
    if t == "note_off":
        return Event(f"{base}/note/{msg.note}", (0, ch), source=device)
    if t == "control_change":
        return Event(f"{base}/cc/{msg.control}", (msg.value, ch), source=device)
    if t == "program_change":
        return Event(f"{base}/pc", (msg.program, ch), source=device)
    if t == "pitchwheel":
        return Event(f"{base}/pitch", (msg.pitch, ch), source=device)
    if t == "aftertouch":
        return Event(f"{base}/aftertouch", (msg.value, ch), source=device)
    return None


def event_to_message(device: str, ev: Event):
    """Translate a ``/midi/out/<dev>/...`` event into a mido message."""
    import mido

    rest = ev.address.removeprefix(f"/midi/out/{device}/").split("/")
    args = list(ev.args)

    def chan(i: int) -> int:
        return (int(args[i]) - 1) % 16 if len(args) > i else 0

    def val(i: int, lo: int = 0, hi: int = 127) -> int:
        return max(lo, min(hi, int(args[i]))) if len(args) > i else hi

    kind = rest[0]
    if kind == "note" and len(rest) == 2:
        v = val(0)
        t = "note_on" if v > 0 else "note_off"
        return mido.Message(t, note=int(rest[1]), velocity=v, channel=chan(1))
    if kind == "cc" and len(rest) == 2:
        return mido.Message("control_change", control=int(rest[1]), value=val(0), channel=chan(1))
    if kind == "pc":
        return mido.Message("program_change", program=val(0), channel=chan(1))
    if kind == "pitch":
        return mido.Message("pitchwheel", pitch=val(0, -8192, 8191), channel=chan(1))
    raise ValueError(f"unsupported MIDI out address {ev.address}")


def find_port(names: list[str], wanted: str) -> str:
    w = wanted.lower()
    for n in names:
        if w in n.lower():
            return n
    raise LookupError(f"no MIDI port matching {wanted!r}; available: {names}")


@register("midi")
class MidiAdapter(Adapter):
    def __init__(self, name, config, bus) -> None:
        super().__init__(name, config, bus)
        self.direction = config.get("direction", "both")
        self._clock_in: MidiClockIn | None = None
        self._inport = None
        self._outport = None

    def follow_clock(self, clock: Clock) -> None:
        self._clock_in = MidiClockIn(clock)

    def _on_message(self, loop: asyncio.AbstractEventLoop, msg: Any) -> None:
        # Called on the rtmidi thread: hop onto the event loop.
        loop.call_soon_threadsafe(self._dispatch, msg)

    def _dispatch(self, msg: Any) -> None:
        if msg.type in _REALTIME or msg.type == "songpos":
            if self._clock_in:
                if msg.type == "songpos":
                    self._clock_in.feed(MIDI_SPP, (msg.pos & 0x7F, msg.pos >> 7))
                else:
                    self._clock_in.feed(_REALTIME[msg.type])
            return
        ev = message_to_event(self.name, msg)
        if ev:
            self.bus.publish(ev)

    async def run(self) -> None:
        import mido

        loop = asyncio.get_running_loop()
        wanted = self.config.get("port", self.name)
        tasks = []
        if self.direction in ("in", "both"):
            port = find_port(mido.get_input_names(), self.config.get("in_port", wanted))
            self._inport = mido.open_input(port, callback=lambda m: self._on_message(loop, m))
            self.log.info("MIDI in open", extra={"fields": {"port": port}})
        if self.direction in ("out", "both"):
            port = find_port(mido.get_output_names(), self.config.get("out_port", wanted))
            self._outport = mido.open_output(port)
            self.log.info("MIDI out open", extra={"fields": {"port": port}})
            tasks.append(asyncio.create_task(self._send_loop()))
            if self.config.get("send_clock"):
                out = self._outport
                clock_out = MidiClockOut(self.bus, lambda b: out.send(mido.Message.from_bytes(b)))
                tasks.append(asyncio.create_task(clock_out.run()))
        try:
            await asyncio.gather(*tasks) if tasks else await asyncio.Event().wait()
        finally:
            for t in tasks:
                t.cancel()

    async def _send_loop(self) -> None:
        sub = self.bus.subscribe(f"/midi/out/{self.name}/...", name=f"midi-out:{self.name}")
        try:
            async for ev in sub:
                try:
                    self._outport.send(event_to_message(self.name, ev))
                except (ValueError, TypeError) as e:
                    self.log.warning("bad MIDI out event", extra={"fields": {"error": str(e)}})
        finally:
            sub.close()

    async def close(self) -> None:
        for p in (self._inport, self._outport):
            if p is not None:
                p.close()
        self._inport = self._outport = None
