# ADR 0001: Core language

- **Status:** Accepted 2026-12-21 (Phase 1, issue #1)
- **Date:** 2026-12-21
- **Supersedes:** an earlier draft of this ADR that chose Python + asyncio.
  Steve reversed that the same day: performance and reliability outrank reuse
  of existing Python libraries and submodules.

## Context

Lux's core runs the clock, the event bus, the cue/setlist engine and the device
adapters. It must keep lights, MIDI and video in time with the music on stage,
for a whole set, without hiccups.

Timing budget for the things the core drives:

| Output | Refresh / tolerance |
|---|---|
| DMX512 | ~44 frames/s max (≈23 ms per frame) |
| Art-Net / sACN | usually 30–44 frames/s |
| MIDI clock | 24 pulses per quarter note (≈20.8 ms at 120 BPM) |
| Perceived light-to-beat sync | ~10–20 ms is generally unnoticeable |

Candidates:

| | Python | Rust | C++ |
|---|---|---|---|
| Timing jitter | 1–2 ms typical (GC, GIL, scheduler) | Sub-ms, no GC | Sub-ms, no GC |
| Memory / thread safety | Runtime errors | Checked at compile time | Manual |
| Reuse of `inc/` | PyDMXControl, luxpy, OLA client | Rewrite or bridge | OLA, QLC+ |
| MIDI / OSC / async | mido, python-osc, asyncio | midir, rosc, tokio | RtMidi, liblo, asio |
| Deploy to small boards (Pi) | Needs interpreter + deps | One static binary | One binary, harder builds |
| Prototyping speed | Fast | Medium | Slow |

## Decision

Write the Lux core in **Rust (stable, 2024 edition)** on the **tokio** async
runtime.

- One Cargo workspace. The core library crate (`lux-core`) holds the clock,
  bus, show model and adapters; the `lux` binary crate is the show runner CLI.
- Each adapter runs as its own tokio task under a supervisor, so a panic or
  error restarts that adapter only. Blocking device I/O runs in
  `spawn_blocking` or on the device library's own thread.
- No `unsafe` in Lux's own code unless an ADR says why.
- Firmware for custom devices (Phase 5–6) is C/C++ (or embedded Rust where it
  fits) on Teensy/ESP32/nRF; this ADR covers the host-side core only.

## Consequences

- Deterministic timing and memory/thread safety checked by the compiler;
  a single binary to deploy on stage machines.
- Python libraries in `inc/` (PyDMXControl, luxpy) can't be imported. Colour
  science (Phase 2) uses Rust crates such as `palette` or a port of the needed
  luxpy routines. See the submodule audit.
- Every event and log line carries a monotonic timestamp, so latency and
  jitter are measured from day one (issue #7).
- Dev baseline: `cargo fmt`, `cargo clippy -D warnings`, `cargo test` (issue #3).
