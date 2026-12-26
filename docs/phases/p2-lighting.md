# Phase 2: Lighting and LED control

**Goal:** Run a full song's light show from a cue list.

**Branch:** `develop/p2/main` (features on `develop/p2/<feature>`)

## To-do

- [ ] **Fixture model and patching with Open Fixture Library import**: Fixture/channel model, universe patching, and importing fixture definitions from Open Fixture Library.
- [ ] **Scenes, chases and cue lists with fades**: Scene and chase primitives and an ordered cue list with fade times and follow/wait behaviour.
- [ ] **Tempo-synced effect generators**: LFOs, function generators and envelopes locked to the master clock, assignable to any fixture parameter.
- [x] **Art-Net and sACN output**: Lux sends network DMX itself, for visualizers and real lights, without OLA. See [dmx.md](../dmx.md).
- [ ] **Pixel mapping for LED strips and matrices**: Map effects onto pixel layouts and send to ESP32 nodes over Art-Net, sACN or DDP.
- [ ] **Color handling with luxpy**: Per-fixture gamut and white-balance correction so the same color looks consistent across fixtures.
- [ ] **2D visualizer**: Simple visualizer for programming and testing cues without the physical rig.
- [ ] **Laser output through Libera** (#58): Draw shapes with RGB galvo lasers from show files, with arming, brightness and zone limits, and a simulated laser for testing. See [lasers.md](../lasers.md).
- [ ] **Laser controller board and firmware** (#67): Our own KiCad board, based on ILDAWaveX16V2, and firmware that goes dark reliably, before a real laser is connected.
- [ ] **Laser commissioning** (#59): Alignment to the stage, several zones per laser, colour balance, and a written hardware safety check.
- [ ] **Laser content** (#60): ILDA files, SVG import and text.

## Exit check

One song plays start to finish from a cue list with beat-synced effects.
