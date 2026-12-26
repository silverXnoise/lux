# Architecture decision records

One file per decision: `NNNN-short-title.md` with Context, Decision, Consequences.

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-core-language.md) | The core is written in Rust on tokio | Accepted |
| [0002](0002-event-bus.md) | In-process event bus with OSC-style addresses; OSC over UDP to other programs | Accepted; delivery confirmation for OSC not built |
| [0003](0003-show-file-format.md) | Show files are YAML 1.2, checked when loaded | Accepted; `include:` not built |
| [0004](0004-laser-output.md) | Lasers go through Libera in a separate program; the controller is ILDAWaveX16V2 | Accepted; not tried on a real laser |

## Smaller decisions

Choices that don't need their own record. Dates are UTC.

| Date | Decision | Details |
|---|---|---|
| 2026-12-21 | Phase pull requests go into `develop/v0.0.1`, never `main` | [branching.md](../branching.md) |
| 2026-12-21 | Pull request titles start with the Notion ID, like `[LUX-11]` | [branching.md](../branching.md) |
| 2026-12-21 | OLA runs as a separate service; most submodules should be dropped | [Submodule audit](../architecture/submodule-audit.md) |
| 2026-12-22 | grandMA3 is the virtual rig for now, driven over OSC. Replaced by Beam on 2026-12-26 | [Test stage](../../visualizer/grandma3/README.md) |
| 2026-12-22 | Plan for RGB galvo lasers and LED panels in the rig, mixing vector shapes with video | [Phase 7](../phases/p7-video.md) |
| 2026-12-24 | Cube outlines will be drawn by lasers in a later step; the lit edges in grandMA3 are a stand-in | [Phase 2](../phases/p2-lighting.md), #60 |
| 2026-12-25 | The laser controller is our fork of ILDAWaveX16V2, replacing GalvOS | [ADR 0004](0004-laser-output.md) |
| 2026-12-25 | We lay out our own controller board in KiCad instead of buying ready-made ones | #67 |
| 2026-12-25 | The controller board and first real laser stay in Phase 2, with firmware changes also later in the phase | [Phase 2](../phases/p2-lighting.md), #67 |
| 2026-12-26 | Beam is the visualizer for now. The set and stage design is also kept in Blender, for making new animations and effects to use in Beam | [Visualizers](../../visualizer/README.md) |
| 2026-12-26 | Lux sends Art-Net and sACN itself, so OLA is only needed for USB interfaces | [dmx.md](../dmx.md) |
