# Phase 4: Follow-the-band mode

**Goal:** The show follows the musicians when there's no click.

**Branch:** `develop/p4/main` (features on `develop/p4/<feature>`)

## To-do

- [ ] **Audio input and FFT analysis**: Low-latency audio input and spectral analysis feeding the core.
- [ ] **Onset and beat tracking with tempo follow**: Detect onsets and beats and steer the master clock to follow the band.
- [ ] **Instrument MIDI as triggers**: Use drum triggers and keyboard MIDI as cue and effect triggers.
- [ ] **Manual-assist controls**: Tap tempo, next-section and hold controls for the operator or performer.
- [ ] **Switch between click-locked and follow modes**: Change modes mid-set without a jump in tempo or lighting.

## Exit check

Lights stay with a live drummer through a tempo change, with no click.
