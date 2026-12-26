# Phase 5: Custom controllers and firmware

**Goal:** Your own interfaces, built on shared firmware.

**Branch:** `develop/p5/main` (features on `develop/p5/<feature>`)

## To-do

- [ ] **Device protocol spec**: Discovery, identity and message format shared by all custom hardware.
- [ ] **Shared firmware base for Teensy, ESP32 and nRF**: Common firmware library: Teensy USB-MIDI, ESP32 Wi-Fi/ESP-NOW with OSC, nRF BLE-MIDI.
- [ ] **First controller prototypes**: Build first prototypes, such as a foot controller and an instrument-mounted sensor.
- [ ] **Schematics, PCBs and enclosures**: KiCad schematics/PCBs and enclosure designs under hardware/. The laser controller board is in [Phase 2](p2-lighting.md) (#67).
- [ ] **Latency and RF reliability testing**: Measure latency and dropouts under stage-like RF conditions and document results.

## Exit check

Two custom devices control the show reliably, with latency documented.
