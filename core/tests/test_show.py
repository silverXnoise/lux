import textwrap

import pytest

from lux.show import ShowError, load, parse


def write(tmp_path, text):
    p = tmp_path / "s.lux.yaml"
    p.write_text(textwrap.dedent(text))
    return p


def test_load_example(tmp_path):
    p = write(
        tmp_path,
        """
        lux_show: 1
        name: Bench
        clock: { bpm: 128, autostart: false }
        devices:
          pads: { adapter: midi, port: Push }
          rig: { adapter: ola, universe: 1 }
        mappings:
          - on: /midi/in/pads/note/36
            do: { set: /dmx/out/rig/1, value: "velocity * 2" }
          - on: /clock/bar
            do:
              - { emit: /log/out/x/bar, args: [value] }
              - { set: /dmx/out/rig/2, value: 0 }
        """,
    )
    show = load(p)
    assert show.bpm == 128 and show.autostart is False
    assert show.mappings[0].on == "/midi/in/pads/note/36"  # 'on' not parsed as YAML 1.1 bool
    assert [a.kind for a in show.mappings[1].actions] == ["emit", "set"]


@pytest.mark.parametrize(
    "data,msg",
    [
        ({"name": "x"}, "lux_show"),
        ({"lux_show": 1, "name": "x", "bogus": 1}, "bogus"),
        ({"lux_show": 1, "name": "x", "devices": {"Bad Name": {"adapter": "log"}}}, "devices"),
        (
            {"lux_show": 1, "name": "x", "mappings": [{"on": "/a", "do": {"set": "/b"}}]},
            "mappings/0/do",
        ),
        (
            {
                "lux_show": 1,
                "name": "x",
                "mappings": [{"on": "/a", "do": {"emit": "/b", "args": ["os.system(1)"]}}],
            },
            "may be called",
        ),
        ({"lux_show": 1, "name": "x", "clock": {"source": "ghost"}}, "not a device"),
    ],
)
def test_invalid(data, msg):
    with pytest.raises(ShowError, match=msg):
        parse(data)
