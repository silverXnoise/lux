# ADR 0001: Core language

- **Status:** Accepted 2026-12-21 (Phase 1, issue #1)
- **Date:** 2026-12-21

## Context

Lux's core runs the clock, the event bus, the cue/setlist engine and the device
adapters. It must keep lights, MIDI and video in time with the music, and it
should get to a working "MIDI pad changes a fixture" rig quickly.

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
| Prototyping speed | Fast | Medium | Slow |
| Timing jitter | 1–2 ms typical (GC, GIL, scheduler) | Sub-ms | Sub-ms |
| Reuse of `inc/` | PyDMXControl, luxpy, OLA Python client | Bindings needed | OLA, QLC+ (C++) |
| MIDI / OSC libraries | mido + python-rtmidi, python-osc | midir, rosc | RtMidi, liblo |
| Deploy to small boards (Pi) | Fine | Best | Fine |

## Decision

Write the Lux core in **Python 3.11+ with asyncio**.

- One asyncio event loop owns the clock and event bus. Blocking device I/O runs
  in adapter tasks or threads so it never stalls the loop.
- Timing-critical pieces sit behind narrow interfaces (clock source, DMX
  output) so they can later be replaced by a Rust extension (PyO3) or a
  separate process without touching the rest of the core.
- Firmware for custom devices (Phase 5–6) is C/C++ on Teensy/ESP32/nRF; this
  ADR covers the host-side core only.

## Consequences

- Fastest route to the Phase 1 exit check, with direct reuse of PyDMXControl
  and luxpy.
- Every adapter and the clock log timestamps from `time.perf_counter_ns()`,
  so jitter is measured from day one (issue #7). If measured jitter exceeds
  ~5 ms at the outputs, revisit with a Rust clock/output process.
- Python packaging (`pyproject.toml`), ruff and pytest become the dev baseline
  (issue #3).
