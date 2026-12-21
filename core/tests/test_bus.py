import pytest

from lux.bus import Bus, Event, compile_pattern


@pytest.mark.parametrize(
    "pattern,address,ok",
    [
        ("/midi/in/pads/note/36", "/midi/in/pads/note/36", True),
        ("/midi/in/*/note/*", "/midi/in/pads/note/36", True),
        ("/midi/in/*/note", "/midi/in/pads/note/36", False),
        ("/midi/in/pads/note/3?", "/midi/in/pads/note/36", True),
        ("/midi/in/pads/note/[0-3]6", "/midi/in/pads/note/36", True),
        ("/midi/in/pads/note/[!3]6", "/midi/in/pads/note/36", False),
        ("/clock/{tick,beat}", "/clock/beat", True),
        ("/clock/{tick,beat}", "/clock/bar", False),
        ("/midi/...", "/midi/in/pads/note/36", True),
        ("/midi/...", "/midi", True),
        ("/midi/...", "/midifoo", False),
    ],
)
def test_patterns(pattern, address, ok):
    assert (compile_pattern(pattern).match(address) is not None) is ok


async def test_publish_routes_to_matching_subscribers():
    bus = Bus()
    notes = bus.subscribe("/midi/in/*/note/*")
    everything = bus.subscribe("/...")
    assert bus.emit("/midi/in/pads/note/36", 100, source="test") == 2
    assert bus.emit("/clock/tick", 0) == 1
    ev = await notes.get()
    assert ev.args == (100,) and ev.source == "test" and ev.parts[-1] == "36"
    assert everything.queue.qsize() == 2


def test_full_queue_drops_oldest_and_never_blocks():
    bus = Bus()
    slow = bus.subscribe("/x", maxsize=2, name="slow")
    for i in range(5):
        bus.publish(Event("/x", (i,)))
    assert slow.dropped == 3
    assert [slow.get_nowait().args[0] for _ in range(2)] == [3, 4]
    assert bus.stats()["subscribers"]["slow"]["dropped"] == 3


def test_unsubscribe():
    bus = Bus()
    sub = bus.subscribe("/x")
    sub.close()
    assert bus.emit("/x") == 0
