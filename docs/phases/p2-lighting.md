# Phase 2: Lighting and LED control

**Goal:** Run a full song's light show from a cue list.

**Branch:** `develop/p2/main` (features on `develop/p2/<feature>`)

## To-do

- [ ] **Fixture model and patching with Open Fixture Library import**: Fixture/channel model, universe patching, and importing fixture definitions from Open Fixture Library.
- [ ] **Scenes, chases and cue lists with fades**: Scene and chase primitives and an ordered cue list with fade times and follow/wait behaviour.
- [ ] **Tempo-synced effect generators**: LFOs, function generators and envelopes locked to the master clock, assignable to any fixture parameter.
- [ ] **Pixel mapping for LED strips and matrices**: Map effects onto pixel layouts and send to ESP32 nodes over Art-Net, sACN or DDP.
- [ ] **Color handling with luxpy**: Per-fixture gamut and white-balance correction so the same color looks consistent across fixtures.
- [ ] **2D visualizer**: Simple visualizer for programming and testing cues without the physical rig.

## Exit check

One song plays start to finish from a cue list with beat-synced effects.
