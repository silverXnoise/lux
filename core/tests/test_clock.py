import asyncio
import time

from lux.bus import Bus
from lux.clock import (
    MIDI_CLOCK,
    MIDI_CONTINUE,
    MIDI_SPP,
    MIDI_START,
    MIDI_STOP,
    Clock,
    MidiClockIn,
    MidiClockOut,
    Position,
)


class FakeTime:
    def __init__(self):
        self.t = 0

    def __call__(self):
        return self.t


def drain(sub):
    out = []
    while not sub.queue.empty():
        out.append(sub.get_nowait())
    return out


def test_position_math():
    p = Position(ticks=24 * 4 * 2 + 24 * 3 + 12)  # bar 3, beat 4, half way
    assert (p.bar, p.beat_in_bar, p.phase) == (2, 3, 0.5)
    assert str(p) == "3.4.12"


def test_ticks_publish_beats_and_bars():
    bus = Bus()
    beats = bus.subscribe("/clock/beat")
    bars = bus.subscribe("/clock/bar")
    clock = Clock(bus)
    clock.tick()  # not running: ignored
    assert clock.ticks == 0
    clock.start()
    for _ in range(24 * 8):
        clock.tick()
    assert [e.args[0] for e in drain(beats)] == list(range(8))
    assert [e.args[0] for e in drain(bars)] == [0, 1]


async def test_internal_clock_keeps_time():
    bus = Bus()
    clock = Clock(bus, bpm=600)  # 240 ticks/s
    task = asyncio.create_task(clock.run())
    clock.start()
    t0 = time.perf_counter()
    await asyncio.sleep(0.5)
    ticks = clock.ticks
    elapsed = time.perf_counter() - t0
    clock.stop()
    task.cancel()
    expected = elapsed * 240
    assert abs(ticks - expected) <= 6, (ticks, expected)


async def test_tempo_change_reanchors():
    bus = Bus()
    clock = Clock(bus, bpm=300)
    task = asyncio.create_task(clock.run())
    clock.start()
    await asyncio.sleep(0.2)
    clock.bpm = 600
    before = clock.ticks
    await asyncio.sleep(0.25)
    gained = clock.ticks - before
    task.cancel()
    assert 45 <= gained <= 75, gained  # ~60 ticks at 240/s


def test_midi_clock_in_follows_tempo_and_transport():
    bus = Bus()
    now = FakeTime()
    clock = Clock(bus, bpm=120, now_ns=now)
    follower = MidiClockIn(clock)
    follower.feed(MIDI_START)
    interval = int(60e9 / (140 * 24))
    for _ in range(48):
        follower.feed(MIDI_CLOCK)
        now.t += interval
    assert clock.ticks == 48
    assert abs(clock.bpm - 140) < 0.1
    follower.feed(MIDI_STOP)
    follower.feed(MIDI_CLOCK)
    assert clock.ticks == 48
    follower.feed(MIDI_SPP, (16, 0))  # 16 sixteenths = bar 2
    follower.feed(MIDI_CONTINUE)
    assert clock.position.bar == 1


def test_midi_clock_out_bytes():
    bus = Bus()
    sent = []
    out = MidiClockOut(bus, sent.append)
    clock = Clock(bus)
    clock.start()
    clock.tick()
    clock.stop()
    for ev in drain(out.sub):
        out.handle(ev)
    assert sent == [[MIDI_START], [MIDI_CLOCK], [MIDI_STOP]]
