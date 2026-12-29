# Phase 3: Ableton Live and Push 2

**Goal:** Live drives the show; Push 2 controls both Live and Lux.

**Branch:** `develop/p3/main` (features on `develop/p3/<feature>`)

## To-do

- [ ] **Ableton Link sync**: Join an Ableton Link session so Lux and Live share tempo and phase.
- [ ] **Live bridge for clip, scene and locator events**: Use AbletonOSC or a Max for Live device to turn Live clip/scene/locator events into Lux cues.
- [ ] **Backing tracks, click and setlist structure**: Route backing tracks and click from Live, and model songs, sections and setlists in Lux.
- [ ] **Patch and preset changes per song section**: Send MIDI PC/CC/SysEx to synths and effects on song-section changes.
- [ ] **Push 2 as a Lux control surface**: Map Push 2 pads and encoders to Lux and draw custom pages on its display. An [emulator](../../tools/push2-sim/README.md) stands in for the hardware, and [`push.py`](../../visualizer/cube-wall/README.md#play-from-a-push) plays the cube-wall shows from it. The real Push still needs a USB display driver and its MIDI port in `push.py`.

## Exit check

A three-song set runs from Live with lights and patch changes following, operated from Push 2.
