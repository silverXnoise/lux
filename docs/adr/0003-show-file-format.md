# ADR 0003: Show-file format

- **Status:** Proposed (Phase 1, issue #2)
- **Date:** 2026-12-21

## Context

A show file describes the rig (devices, fixtures, patch), the mappings from
inputs to actions, and later the songs, cue lists and setlist. It is edited by
hand early on and by tools later, and it must be diffable in git so changes
before a gig are reviewable.

Options: YAML, JSON, TOML, a SQLite file (QLC+-style XML was ruled out).

## Decision

- Show files are **YAML** (`*.lux.yaml`), loaded with a safe loader only.
- Structure is validated against a **JSON Schema** shipped with the core
  (`core/lux/schema/show.schema.json`), and the file carries a
  `lux_show: <schema version>` key so old files can be migrated.
- Large or generated data (fixture libraries, pixel maps) can live in separate
  files referenced with `include:` paths.
- Tools that write show files keep key order and comments
  (ruamel.yaml round-trip mode).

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
- Adds `pyyaml`/`ruamel.yaml` and `jsonschema` as core dependencies.
