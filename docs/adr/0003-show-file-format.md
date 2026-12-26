# ADR 0003: Show-file format

- **Status:** Accepted, merged 2026-12-21 (Phase 1, issue #2)
- **Date:** 2026-12-21 (revised for Rust, ADR 0001)

## Context

A show file describes the rig (devices, fixtures, patch), the mappings from
inputs to actions, and later the songs, cue lists and setlist. It is edited by
hand early on and by tools later, and it must be diffable in git so changes
before a gig are reviewable.

Options: YAML, JSON, TOML, a SQLite file (QLC+-style XML was ruled out).

## Decision

- Show files are **YAML 1.2** (`*.lux.yaml`), parsed with `serde-saphyr`
  (so `on:`/`yes:` stay plain strings, unlike YAML 1.1).
- Structure is defined by typed Rust structs with `deny_unknown_fields`, so
  typos and wrong types fail at load with a path to the bad key. A JSON
  Schema is generated from the same structs (`schemars`) for editor
  autocompletion, so the two can't drift.
- The file carries `lux_show: <schema version>` so old files can be migrated.
- Large or generated data (fixture libraries, pixel maps) can live in separate
  files referenced with `include:` paths. _Not built yet._

Minimal Phase 1 example:

```yaml
lux_show: 1
name: Bench test
clock:
  bpm: 120
devices:
  pads:   { adapter: midi, port: "Ableton Push 2" }
  rig:    { adapter: ola, universe: 1 }
mappings:
  - on: /midi/in/pads/note/36
    do: { set: /dmx/out/rig/1, value: "velocity * 2" }
```

## Consequences

- Human-friendly, comment-friendly and reviewable in pull requests.
- YAML's loose typing is contained by schema validation at load time; a show
  that fails validation never starts.
- Adds `serde`, `serde-saphyr` and `schemars` as core dependencies. Comment-
  preserving round-trip editing by tools is deferred until a tool needs it.
