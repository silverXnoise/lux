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

DMX goes through the Open Lighting Architecture daemon, which Lux talks to over
its HTTP API:

- Debian/Ubuntu/Raspberry Pi OS: `sudo apt install ola`
- macOS: `brew install ola`
- Windows: run OLA on a Raspberry Pi or in WSL2 and point Lux at it over the
  network.

Open <http://localhost:9090> to patch a USB DMX interface or Art-Net/sACN
output to universe 1.

## Layout

| Path | What |
|---|---|
| `core/lux-core/` | Library crate: clock, bus, show model, adapters |
| `core/lux/` | `lux` binary: show runner CLI |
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
