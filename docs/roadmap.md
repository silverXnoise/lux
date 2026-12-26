# Lux roadmap


## What exists today

_As of 2026-12-26. Everything here is on `develop/v0.0.1`._

- **Core engine (Phase 1, merged 2026-12-25):** a Rust program with a master clock, event bus, YAML show files, a command line, and adapters for MIDI, OSC, DMX through OLA, and logging. Not yet run with a real controller and fixture.
- **Laser output (first Phase 2 item, merged):** shapes from a show file go to laser controllers through Libera. Tested against a simulated laser only. See [lasers.md](lasers.md).
- **Art-Net and sACN output (merged):** Lux sends network DMX without OLA. See [dmx.md](dmx.md).
- **Visualizers:** Beam previews shows and Blender is where their content is designed. There's a cube set with two shows and templates for making more, and the earlier grandMA3 test stage. See [visualizer/](../visualizer/README.md).
- **Laser controller, chosen but not built:** our fork of ILDAWaveX16V2, on a board laid out in KiCad (#67).
- **Submodules:** twelve under `inc/`, including the ones due for removal, plus `inc/ILDAWaveX16` on `main` only. The [audit](architecture/submodule-audit.md) says which should go.
- **Gear:** Ableton Live + Push 2, assorted MIDI controllers, Teensy / ESP32 / nRF boards, assorted LED lights and fixtures.

**Next:** the rest of Phase 2. The Phase 1 hardware check is still owed. Decisions are listed in [adr/](adr/README.md).

## Architecture at a glance

```
 Inputs                        Lux Core                         Outputs
 ------                        --------                         -------
 Ableton Live (Link, OSC) ─┐   ┌───────────────────────────┐   ┌─ DMX (via OLA), Art-Net, sACN
 Push 2 (pads, display)  ──┤   │ Clock: Link, MIDI clock,  │   ├─ LED pixels (ESP32: Art-Net/DDP)
 MIDI controllers        ──┼──▶│   MTC/LTC, beat tracker   │──▶├─ MIDI out (patch/preset changes)
 Custom devices          ──┤   │ Event bus (OSC-shaped)    │   ├─ OSC out (Live, other apps)
  (USB-MIDI, Wi-Fi, BLE)   │   │ Cue / setlist engine      │   ├─ Video (ffmpeg / mpv / NDI)
 Audio in (FFT, onsets)  ──┘   │ Effects: LFOs, envelopes  │   ├─ Lasers (via Libera)
                               │ Show file (versioned)     │   └─ Operator UI (web + Push 2)
                               └───────────────────────────┘
```

Design rules: every device talks to the core through an adapter; the core never blocks on a device; the show keeps running if any one adapter dies.

## Phases

Branches: `develop/pN/main` per phase, features on `develop/pN/<feature>`, phases PR into `develop/v0.0.1`.

### Phase 1: Foundations and core engine
**Goal:** a skeleton that turns a MIDI note into a light change through the core.
- [x] Core language: Rust on tokio ([ADR 0001](adr/0001-core-language.md))
- [x] Event bus and show-file format: in-process bus with OSC-style addresses ([ADR 0002](adr/0002-event-bus.md)), YAML 1.2 ([ADR 0003](adr/0003-show-file-format.md))
- [x] Repo layout (`core/`, `adapters/`, `firmware/`, `hardware/`, `docs/`), dev setup, CI
- [x] Audit existing submodules: keep, replace, or drop each (OLA, midimonster, PyDMXControl, luxpy, cedarserver, glight, QLC+)
- [x] Master clock with internal tempo + MIDI clock in/out
- [x] Adapters MVP: MIDI in/out, OSC in/out, DMX out via OLA
- [x] Logging and a CLI to run a show file
**Exit check:** pressing a pad on a MIDI controller changes a real fixture, with latency logged. _Not run on real hardware yet._

### Phase 2: Lighting and LED control
**Goal:** run a full song's light show from a cue list.
- [ ] Fixture model and patching, importing Open Fixture Library definitions
- [ ] Scenes, chases, cue lists with fades
- [ ] Effect generators: LFOs, function generators, envelopes, all tempo-synced
- [x] Art-Net and sACN output from Lux itself ([dmx.md](dmx.md))
- [ ] Pixel mapping for LED strips/matrices (ESP32 nodes over Art-Net/sACN/DDP)
- [ ] Color handling in Rust with the `palette` crate (gamut, white balance per fixture); luxpy is only a reference
- [ ] Simple 2D visualizer for programming without the rig
- [x] RGB galvo laser output through Libera ([lasers.md](lasers.md)), tested on a simulated laser (#58)
- [ ] Our own laser controller board and firmware (#67), later in this phase
- [ ] Laser commissioning on real hardware (#59), after #67
- [ ] Laser content: ILDA files, SVG, text, and cube outlines drawn by laser (#60)
**Exit check:** one song plays start to finish from a cue list with beat-synced effects.

### Phase 3: Ableton Live and Push 2
**Goal:** Live drives the show; Push 2 controls both Live and Lux.
- [ ] Ableton Link sync
- [ ] Live bridge (AbletonOSC or a Max for Live device): clip/scene/locator events become Lux cues
- [ ] Backing tracks and click routed from Live, with song/setlist structure in Lux
- [ ] Patch and preset changes to synths and effects (MIDI PC/CC/SysEx) per song section
- [ ] Push 2 as a Lux surface: pad and encoder mapping, custom display pages
**Exit check:** a three-song set runs from Live with lights and patch changes following, operated from Push 2.

### Phase 4: Follow-the-band mode
**Goal:** the show follows the musicians when there's no click.
- [ ] Audio input and FFT analysis
- [ ] Onset and beat tracking, tempo follow
- [ ] Instrument MIDI as triggers (drum triggers, keyboard)
- [ ] Manual-assist controls: tap tempo, next-section, hold
- [ ] Switch cleanly between click-locked and follow modes mid-set
**Exit check:** lights stay with a live drummer through a tempo change, no click.

### Phase 5: Custom controllers and firmware
**Goal:** your own interfaces, built on shared firmware.
- [ ] Device protocol spec (discovery, identity, messages) for all custom hardware
- [ ] Shared firmware base: Teensy (USB-MIDI), ESP32 (Wi-Fi/ESP-NOW, OSC), nRF (BLE-MIDI)
- [ ] First prototypes, e.g. foot controller and an instrument-mounted sensor
- [ ] Schematics/PCBs (KiCad) and enclosures under `hardware/` (the laser controller board is in Phase 2)
- [ ] Measure latency and dropout on stage-like RF conditions
**Exit check:** two custom devices control the show reliably, latency documented.

### Phase 6: Custom fixtures
**Goal:** your own LED fixtures in the rig.
- [ ] LED driver board design (ESP32/Teensy), DMX and Art-Net/sACN receive
- [ ] Power, thermal and safety design notes
- [ ] Fixture definitions for your own builds (Open Fixture Library format)
- [ ] Build, burn-in and test a small batch
**Exit check:** your own fixtures run alongside commercial ones from the same cue list.

### Phase 7: Video and visuals
**Goal:** video and generative visuals cued with the show.
- [ ] Video playback and cueing (ffmpeg/mpv; NDI/Spout/Syphon out)
- [ ] Generative visuals driven by the same clock and effects
- [ ] Projection and 3D surface mapping
- [ ] LED wall / pixel-map crossover with Phase 2
- [ ] Laser vectors lined up with video and LED panels
**Exit check:** video cues stay frame-accurate to the music through a full song.

### Phase 8: Show hardening and operator tools
**Goal:** a rig you'd trust at a real gig.
- [ ] Watchdogs, adapter auto-restart, backup machine failover
- [ ] Web operator UI (status, setlist, overrides, blackout)
- [ ] Show-file versioning and pre-show checks
- [ ] Rehearsal tools: record and replay a performance
- [ ] Load-in checklists and operator docs
**Exit check:** a full rehearsal recovers from a pulled cable and a crashed adapter without stopping the song.

## Tracking

- Planning lives in the Notion **Lux Development** database (one page per phase, to-dos in r/Tasks).
- Each phase has a tracking issue, a milestone and a `phase:pN` label; each to-do is an issue.
- See [branching.md](branching.md) for the branch model and [phases/](phases/) for per-phase docs.
