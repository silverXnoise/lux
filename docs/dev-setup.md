# Dev setup

Lux's core is Python 3.11+ (see ADR 0001).

```sh
git clone https://github.com/silverXnoise/lux.git && cd lux
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev,midi,osc]"
pytest            # tests
ruff check .      # lint
ruff format .     # format
lux --version
```

Submodules in `inc/` are not needed to build or test the core; skip them with
a plain clone (see `docs/architecture/submodule-audit.md`).

## DMX output (OLA)

DMX goes through the Open Lighting Architecture daemon:

- Debian/Ubuntu/Raspberry Pi OS: `sudo apt install ola ola-python`
- macOS: `brew install ola`
- Windows: run OLA on a Raspberry Pi or in WSL2 and point Lux at it over the
  network.

Open <http://localhost:9090> to patch a USB DMX interface or Art-Net/sACN
output to universe 1.

## Layout

| Path | What |
|---|---|
| `core/lux/` | Python core: clock, bus, show runner, in-process adapters |
| `core/tests/` | pytest suite |
| `adapters/` | Bridges outside the core (Max for Live, scripts) |
| `firmware/` | Microcontroller firmware (Phase 5–6) |
| `hardware/` | KiCad and enclosure files (Phase 5–6) |
| `docs/` | Roadmap, phase docs, ADRs, architecture notes |
| `inc/` | Upstream submodules (reference; see audit) |

## Run a show

```sh
lux validate examples/bench-log.lux.yaml
lux run examples/bench-log.lux.yaml --duration 5            # text logs
lux --log-format json run examples/bench-log.lux.yaml       # JSON lines, Ctrl-C to stop
```

Every output event carries the timestamp of the input that caused it, so
adapters log `latency_ms` from input to output.

Mapping expressions (`value:`, `args:`, `when:`) may use numbers, arithmetic,
comparisons, `x if c else y`, `args[i]`, and `min max abs round int float
clamp`. Names: `args`, `a0`…`a7`, `value`/`velocity` (first arg), `note`/`last`
(last address segment as a number).

## Adapters (Phase 1)

| `adapter:` | Needs | Bus addresses |
|---|---|---|
| `midi` | `pip install -e ".[midi]"` (mido + python-rtmidi) | `/midi/in/<dev>/note/<n>`, `cc/<n>`, `pc`, `pitch`; same under `/midi/out/<dev>/` |
| `osc` | `pip install -e ".[osc]"` | `/osc/in/<dev>/<addr>`, `/osc/out/<dev>/<addr>` |
| `ola` | a running `olad` (HTTP on :9090) | `/dmx/out/<dev>/<channel> value…` |
| `log` | nothing | `/log/out/<dev>/...` |

`examples/pad-to-light.lux.yaml` is the Phase 1 exit check: pad → DMX with
per-frame latency logging (`--log-level debug`). List MIDI ports with
`python -m mido.ports`.
