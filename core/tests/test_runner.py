import asyncio

from lux.adapters import Adapter, Supervisor, register
from lux.bus import Bus, Event
from lux.runner import MappingEngine, Runner, context_for
from lux.show import parse


def test_context_for_midi_note():
    ctx = context_for(Event("/midi/in/pads/note/36", (100, 0)))
    assert ctx["velocity"] == 100 and ctx["note"] == 36 and ctx["a1"] == 0


async def test_mapping_turns_note_into_dmx_with_origin():
    show = parse(
        {
            "lux_show": 1,
            "name": "t",
            "mappings": [
                {
                    "on": "/midi/in/*/note/*",
                    "when": "velocity > 0",
                    "do": {"set": "/dmx/out/rig/1", "value": "velocity * 2"},
                }
            ],
        }
    )
    bus = Bus()
    out = bus.subscribe("/dmx/out/rig/*")
    engine = MappingEngine(bus, show.mappings)
    task = asyncio.create_task(engine.run_one(show.mappings[0]))
    await asyncio.sleep(0)
    note_on = Event("/midi/in/pads/note/36", (100,))
    bus.publish(note_on)
    bus.publish(Event("/midi/in/pads/note/36", (0,)))  # note off: filtered by `when`
    ev = await asyncio.wait_for(out.get(), 1)
    task.cancel()
    assert ev.args == (200,) and ev.origin_ns == note_on.ts_ns
    assert ev.latency_ms is not None and ev.latency_ms >= 0
    await asyncio.sleep(0)
    assert out.queue.empty()


@register("flaky-test")
class Flaky(Adapter):
    runs = 0

    async def run(self):
        type(self).runs += 1
        if type(self).runs < 3:
            raise RuntimeError("boom")
        await asyncio.Event().wait()


async def test_supervisor_restarts_crashed_adapter():
    sup = Supervisor(max_backoff=0.01)
    sup.start(Flaky("f", {"adapter": "flaky-test"}, Bus()))
    await asyncio.sleep(0.4)
    assert Flaky.runs == 3 and sup.restarts["f"] == 2
    await sup.stop()


async def test_runner_runs_log_show():
    show = parse(
        {
            "lux_show": 1,
            "name": "t",
            "clock": {"bpm": 600},
            "devices": {"console": {"adapter": "log"}},
            "mappings": [{"on": "/clock/beat", "do": {"emit": "/log/out/console/beat"}}],
        }
    )
    runner = Runner(show)
    seen = runner.bus.subscribe("/log/out/console/beat")
    await runner.run(duration=0.35)  # 600 bpm = 10 beats/s
    assert 2 <= seen.queue.qsize() <= 5
    assert runner.engine.errors == 0
