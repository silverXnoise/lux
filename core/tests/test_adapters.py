import asyncio
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from lux.bus import Bus, Event
from lux.clock import Clock

mido = pytest.importorskip("mido")


# --- MIDI ------------------------------------------------------------------
from lux.adapters.midi import MidiAdapter, event_to_message, find_port, message_to_event  # noqa: E402


@pytest.mark.parametrize(
    "msg,address,args",
    [
        (
            mido.Message("note_on", note=36, velocity=100, channel=0),
            "/midi/in/pads/note/36",
            (100, 1),
        ),
        (
            mido.Message("note_off", note=36, velocity=64, channel=9),
            "/midi/in/pads/note/36",
            (0, 10),
        ),
        (mido.Message("control_change", control=7, value=64), "/midi/in/pads/cc/7", (64, 1)),
        (mido.Message("program_change", program=5, channel=1), "/midi/in/pads/pc", (5, 2)),
        (mido.Message("pitchwheel", pitch=-100), "/midi/in/pads/pitch", (-100, 1)),
    ],
)
def test_midi_in_translation(msg, address, args):
    ev = message_to_event("pads", msg)
    assert (ev.address, ev.args) == (address, args)


def test_midi_out_translation():
    m = event_to_message("synth", Event("/midi/out/synth/note/60", (90, 2)))
    assert (m.type, m.note, m.velocity, m.channel) == ("note_on", 60, 90, 1)
    assert event_to_message("synth", Event("/midi/out/synth/note/60", (0,))).type == "note_off"
    m = event_to_message("synth", Event("/midi/out/synth/cc/1", (300,)))
    assert (m.control, m.value) == (1, 127)
    assert event_to_message("synth", Event("/midi/out/synth/pc", (12, 16))).channel == 15
    with pytest.raises(ValueError):
        event_to_message("synth", Event("/midi/out/synth/bogus", ()))


def test_find_port():
    names = ["Ableton Push 2 Live Port", "Ableton Push 2 User Port", "IAC Bus 1"]
    assert find_port(names, "push 2") == names[0]
    with pytest.raises(LookupError, match="available"):
        find_port(names, "Launchpad")


def test_midi_dispatch_publishes_and_follows_clock():
    bus = Bus()
    notes = bus.subscribe("/midi/in/pads/...")
    clock = Clock(bus)
    a = MidiAdapter("pads", {"adapter": "midi"}, bus)
    a.follow_clock(clock)
    a._dispatch(mido.Message("start"))
    for _ in range(24):
        a._dispatch(mido.Message("clock"))
    a._dispatch(mido.Message("note_on", note=36, velocity=1))
    assert clock.ticks == 24 and clock.running
    assert notes.get_nowait().address == "/midi/in/pads/note/36"
    assert notes.queue.empty()  # realtime messages aren't published as notes


# --- OSC -------------------------------------------------------------------
pytest.importorskip("pythonosc")
from lux.adapters.osc import OscAdapter, parse_hostport  # noqa: E402


def test_parse_hostport():
    assert parse_hostport("10.0.0.2:9000") == ("10.0.0.2", 9000)
    assert parse_hostport(":9000", "0.0.0.0") == ("0.0.0.0", 9000)


async def test_osc_loopback():
    bus = Bus()
    rx = OscAdapter("rx", {"adapter": "osc", "listen": "127.0.0.1:0"}, bus)
    rx_task = asyncio.create_task(rx.run())
    while rx.bound is None:  # noqa: ASYNC110
        await asyncio.sleep(0.01)
    tx = OscAdapter("tx", {"adapter": "osc", "send": f"127.0.0.1:{rx.bound[1]}"}, bus)
    tx_task = asyncio.create_task(tx.run())
    inbox = bus.subscribe("/osc/in/rx/...")
    await asyncio.sleep(0.05)
    bus.emit("/osc/out/tx/lux/go", 1, 0.5)
    ev = await asyncio.wait_for(inbox.get(), 2)
    assert ev.address == "/osc/in/rx/lux/go" and ev.args == (1, 0.5)
    for t in (rx_task, tx_task):
        t.cancel()
    await rx.close()


# --- OLA / DMX -------------------------------------------------------------
from lux.adapters.ola import DmxFrame, OlaAdapter, http_sender  # noqa: E402


def test_dmx_frame_apply():
    f = DmxFrame()
    f.apply(Event("/dmx/out/rig/510", (300, 128.6, 7, 9)), "rig")
    assert list(f.data[509:512]) == [255, 129, 7] and f.dirty
    with pytest.raises(ValueError):
        f.apply(Event("/dmx/out/rig/0", (1,)), "rig")


async def test_ola_adapter_sends_changed_frames_with_latency():
    bus = Bus()
    sent = []
    a = OlaAdapter(
        "rig",
        {"adapter": "ola", "fps": 200, "keepalive": 60},
        bus,
        sender=lambda u, d: sent.append((u, d)),
    )
    task = asyncio.create_task(a.run())
    await asyncio.sleep(0.02)
    bus.publish(Event("/dmx/out/rig/1", (255, 10)))
    await asyncio.sleep(0.05)
    task.cancel()
    # an initial blackout frame on start, then one frame for the change
    assert len(sent) == 2 and sent[0][1] == bytes(512)
    universe, frame = sent[1]
    assert universe == 1 and frame[:3] == bytes([255, 10, 0]) and len(frame) == 512
    assert len(a.latencies_ms) == 1 and a.latencies_ms[0] < 50


async def test_ola_adapter_survives_send_failure():
    bus = Bus()
    calls = []

    def flaky(u, d):
        calls.append(d)
        if len(calls) == 1:
            raise OSError("olad down")

    a = OlaAdapter("rig", {"adapter": "ola", "fps": 200, "keepalive": 60}, bus, sender=flaky)
    task = asyncio.create_task(a.run())
    await asyncio.sleep(0.02)
    bus.publish(Event("/dmx/out/rig/1", (99,)))
    await asyncio.sleep(0.05)
    task.cancel()
    assert calls[-1][0] == 99  # kept sending after the failure


def test_http_sender_posts_set_dmx():
    got = {}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"])).decode()
            got["path"] = self.path
            got["form"] = urllib.parse.parse_qs(body)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.handle_request, daemon=True).start()
    http_sender(f"127.0.0.1:{srv.server_port}")(3, bytes([1, 2, 3]))
    srv.server_close()
    assert got["path"] == "/set_dmx"
    assert got["form"] == {"u": ["3"], "d": ["1,2,3"]}


async def test_end_to_end_pad_to_dmx():
    """Phase 1 exit check, simulated: MIDI note in → mapping → DMX frame out, latency logged."""
    from lux.runner import Runner
    from lux.show import parse

    show = parse(
        {
            "lux_show": 1,
            "name": "e2e",
            "devices": {
                "pads": {"adapter": "midi", "port": "fake", "direction": "in"},
                "rig": {"adapter": "ola", "fps": 200, "keepalive": 60},
            },
            "mappings": [
                {
                    "on": "/midi/in/pads/note/36",
                    "do": {"set": "/dmx/out/rig/1", "value": "velocity * 2"},
                }
            ],
        }
    )
    runner = Runner(show)
    sent = []
    runner.adapters["rig"].sender = lambda u, d: sent.append(d)
    runner.adapters["pads"].run = lambda: asyncio.Event().wait()  # no real MIDI port
    await runner.start()
    await asyncio.sleep(0.02)
    runner.adapters["pads"]._dispatch(mido.Message("note_on", note=36, velocity=100))
    await asyncio.sleep(0.05)
    await runner.stop()
    assert sent[-1][0] == 200
    lat = runner.adapters["rig"].latencies_ms
    assert len(lat) == 1 and lat[0] < 50
