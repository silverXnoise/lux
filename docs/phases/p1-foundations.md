# Phase 1: Foundations and core engine

**Goal:** A skeleton that turns a MIDI note into a light change through the core.

**Branch:** `develop/p1/main` (features on `develop/p1/<feature>`)

## To-do

- [ ] **Decide core language and record an ADR**: Compare Python (prototyping speed, PyDMXControl/luxpy reuse) against Rust/C++ (timing determinism). Record the decision as an ADR in docs/adr/.
- [ ] **Decide event bus/IPC and show-file format**: Choose the internal message bus (OSC-shaped internal bus, ZeroMQ, or similar) and the show-file format (YAML/JSON). Record as ADRs.
- [ ] **Set up repo layout, dev environment and CI**: Create core/, adapters/, firmware/, hardware/, docs/ layout, contributor setup notes, and a CI workflow for lint/tests.
- [ ] **Audit existing submodules**: Decide keep/replace/drop for each submodule in inc/: OLA, midimonster, PyDMXControl, luxpy, cedarserver, glight, QLC+. Document reasons.
- [ ] **Master clock with internal tempo and MIDI clock**: Core clock with internal tempo, MIDI clock in/out, and a beat/bar position API that every other module uses.
- [ ] **Adapters MVP: MIDI, OSC, DMX via OLA**: Minimum adapters for MIDI in/out, OSC in/out, and DMX out through OLA, each isolated so a failure can't stall the core.
- [ ] **Logging and show-runner CLI**: Structured logging with latency timestamps, and a CLI that loads and runs a show file.

## Exit check

Pressing a pad on a MIDI controller changes a real fixture, with latency logged.
