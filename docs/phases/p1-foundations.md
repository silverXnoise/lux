# Phase 1: Foundations and core engine

**Goal:** A skeleton that turns a MIDI note into a light change through the core.

**Branch:** `develop/p1/main` (features on `develop/p1/<feature>`)

**Status:** merged into `develop/v0.0.1` on 2026-12-25 (#57). The exit check below has not been run on real hardware.

## To-do

- [x] **Decide core language and record an ADR** (#50): Rust on tokio. See [ADR 0001](../adr/0001-core-language.md).
- [x] **Decide event bus/IPC and show-file format** (#51): In-process bus with OSC-style addresses ([ADR 0002](../adr/0002-event-bus.md)) and YAML 1.2 show files ([ADR 0003](../adr/0003-show-file-format.md)).
- [x] **Set up repo layout, dev environment and CI** (#53): Cargo workspace, [setup notes](../dev-setup.md), and lint and tests on Ubuntu and Windows.
- [x] **Audit existing submodules** (#52): Verdicts are in the [audit](../architecture/submodule-audit.md). Removing the dropped ones is still to do.
- [x] **Master clock with internal tempo and MIDI clock** (#54): Core clock with internal tempo, MIDI clock in/out, and a beat/bar position API that every other module uses.
- [x] **Adapters MVP: MIDI, OSC, DMX via OLA** (#56): Minimum adapters for MIDI in/out, OSC in/out, and DMX out through OLA, each isolated so a failure can't stall the core.
- [x] **Logging and show-runner CLI** (#55): Structured logging with latency timestamps, and a CLI that loads and runs a show file.

Merged along with it: laser output (#62, a Phase 2 item) and the [grandMA3 test stage](../../visualizer/grandma3/README.md) (#63 to #66).

## Exit check

Pressing a pad on a MIDI controller changes a real fixture, with latency logged.

**Not run yet.** It needs a controller, `olad` and a fixture: `lux run examples/pad-to-light.lux.yaml --log-level debug`. Whether a light in grandMA3 is enough to pass it is undecided.
