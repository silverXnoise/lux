# Dev setup

Lux's core is Rust on tokio (see ADR 0001), in one Cargo workspace.

## Toolchain

1. Install Rust with [rustup](https://rustup.rs) (stable, 1.85 or newer).
2. Platform bits for MIDI:
   - Windows: nothing extra (uses WinMM).
   - macOS: nothing extra (uses CoreMIDI).
   - Debian/Ubuntu/Raspberry Pi OS: `sudo apt install libasound2-dev pkg-config`.

```sh
git clone https://github.com/silverXnoise/lux.git && cd lux
cargo build                       # debug build
cargo test --workspace            # tests
cargo clippy --workspace --all-targets -- -D warnings
cargo fmt --all
cargo run -p lux -- --version
cargo build --release             # stage build: target/release/lux(.exe)
```

Submodules in `inc/` are not needed to build or test the core; a plain clone
skips them (see `docs/architecture/submodule-audit.md`).

## DMX output (OLA)

Lux sends sACN and Art-Net by itself, with nothing to install: see
[dmx.md](dmx.md). USB DMX interfaces go through the Open Lighting Architecture
daemon, which Lux talks to over its HTTP API:

- Debian/Ubuntu/Raspberry Pi OS: `sudo apt install ola`
- macOS: `brew install ola`
- Windows: run OLA on a Raspberry Pi or in WSL2 and point Lux at it over the
  network.

Open <http://localhost:9090> to patch a USB DMX interface or Art-Net/sACN
output to universe 1.

No fixtures, or on Windows without OLA? The
[grandMA3 test stage](../visualizer/grandma3/README.md) takes OSC straight from
Lux.

## Layout

| Path | What |
|---|---|
| `core/lux-core/` | Library crate: clock, bus, show model, adapters |
| `core/lux/` | `lux` binary: show runner CLI |
| `adapters/` | Bridges outside the core (laser bridge, Max for Live, scripts) |
| `tools/` | Development helpers (simulated laser, [Push 2 emulator](../tools/push2-sim/README.md)) |
| `examples/` | Show files to run or copy |
| `visualizer/` | [Show previews in Beam, Blender and grandMA3](../visualizer/README.md) |
| `firmware/` | Microcontroller firmware (Phase 5–6); the laser controller's is in `inc/ILDAWaveX16V2` |
| `hardware/` | KiCad and enclosure files (laser controller in Phase 2, the rest in Phase 5–6) |
| `docs/` | Roadmap, phase docs, ADRs, architecture notes |
| `inc/` | Upstream submodules (reference; see audit) |

## Run a show

```sh
cargo run -p lux -- validate examples/bench-log.lux.yaml
cargo run -p lux -- run examples/bench-log.lux.yaml --duration 5        # text logs
cargo run -p lux -- --log-format json run examples/bench-log.lux.yaml   # JSON lines, Ctrl-C to stop
cargo run -p lux -- schema > show.schema.json                           # editor autocompletion
cargo run -p lux -- lasers                                              # list laser controllers (needs the laser bridge)
```

Every output event carries the timestamp of the input that caused it, so
adapters log `latency_ms` from input to output.

Mapping expressions (`value:`, `args:`, `when:`) use
[evalexpr](https://docs.rs/evalexpr) syntax: numbers, arithmetic, comparisons,
`&&`/`||`, `if(cond, a, b)`, `min`, `max`, `floor`, `round`, `abs`, plus Lux's
`clamp(x)` (0–255) and `clamp(x, lo, hi)`. Names: `value`/`velocity` (first
arg), `a0`…`a7`, `n` (arg count), `note`/`last` (last address segment as a
number).

## Adapters

| `adapter:` | Needs | Bus addresses |
|---|---|---|
| `midi` | default `midi` feature (midir; ALSA headers on Linux) | `/midi/in/<dev>/note/<n>`, `cc/<n>`, `pc`, `pitch`, `aftertouch`; same under `/midi/out/<dev>/`. `port: "tcp://127.0.0.1:9202"` is the Push 2 emulator |
| `osc` | nothing | `/osc/in/<dev>/<addr>`, `/osc/out/<dev>/<addr>` |
| `ola` | a running `olad` (HTTP on :9090) | `/dmx/out/<dev>/<channel> value…` |
| `sacn`, `artnet` | nothing ([dmx.md](dmx.md)) | `/dmx/out/<dev>/<channel> value…`, `/dmx/out/<dev>/<universe>/<channel> value…` |
| `laser` | `lux-laser-bridge` (C++, see [lasers.md](lasers.md)) | `/laser/out/<dev>/arm`, `blackout`, `brightness`, `<layer>/<setting>` |
| `log` | nothing | `/log/out/<dev>/...` |

`examples/pad-to-light.lux.yaml` is the Phase 1 exit check: pad → DMX with
per-frame latency logging (`--log-level debug`). Build without MIDI with
`cargo build --no-default-features`.
