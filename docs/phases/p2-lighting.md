# Phase 2: Lighting and LED control

**Goal:** Run a full song's light show from a cue list.

**Branch:** `develop/p2/main` (features on `develop/p2/<feature>`)

**Status:** laser output, Art-Net and sACN output, and show previews in Beam are done and already in `develop/v0.0.1`. Nothing else has started. `develop/p2/main` predates the Phase 1 code, so bring it up to date with `develop/v0.0.1` before branching from it.

## To-do

- [ ] **Fixture model and patching with Open Fixture Library import**: Fixture/channel model, universe patching, and importing fixture definitions from Open Fixture Library.
- [ ] **Scenes, chases and cue lists with fades**: Scene and chase primitives and an ordered cue list with fade times and follow/wait behaviour.
- [ ] **Tempo-synced effect generators**: LFOs, function generators and envelopes locked to the master clock, assignable to any fixture parameter.
- [x] **Art-Net and sACN output**: Lux sends network DMX itself, for visualizers and real lights, without OLA. See [dmx.md](../dmx.md).
- [ ] **Pixel mapping for LED strips and matrices**: Map effects onto pixel layouts and send to ESP32 nodes over Art-Net, sACN or DDP.
- [ ] **Color handling**: In Rust with the `palette` crate; luxpy is only a reference for checking results. Per-fixture gamut and white-balance correction so the same color looks consistent across fixtures.
- [x] **Show previews in Beam** (PR #70): The test stage and a projection-mapped cube set in Beam, designed in Blender, with templates for new shows. See [visualizer/](../../visualizer/README.md).
- [ ] **2D visualizer**: Simple visualizer for programming and testing cues without the physical rig. Until it exists, Beam covers much of this.
- [x] **Laser output through Libera** (#58, PR #62): Draw shapes with RGB galvo lasers from show files, with arming, brightness and zone limits, and a simulated laser for testing. Not tried on a real laser. See [lasers.md](../lasers.md).
- [ ] **Laser controller board and firmware** (#67): Our own KiCad board, based on ILDAWaveX16V2, and firmware that goes dark reliably, before a real laser is connected. Decided on 2026-12-25 to do this later in the phase, and to keep it here rather than with the other PCB work in Phases 5 and 6.
- [ ] **Laser commissioning** (#59): After #67. Alignment to the stage, several zones per laser, colour balance, and a written hardware safety check.
- [ ] **Laser content** (#60): ILDA files, SVG import and text, plus animated outlines of the stage's cubes. All 61 cubes come to about 2,800 points, which one laser at 30,000 points a second redraws about 11 times a second. The target is 25 or more, so split them across lasers or draw fewer at once.

## Exit check

One song plays start to finish from a cue list with beat-synced effects.
