# ADR 0004: Laser output through Libera

- **Status:** Accepted, merged 2026-12-25 (Phase 2, issue #58)
- **Date:** 2026-12-23

## Context

Lux needs to draw vector shapes with RGB galvo lasers, in time with lights and
video. A galvo laser is not a DMX fixture: it needs a steady stream of about
30,000 points a second, and each controller brand has its own protocol.

Steve asked for [Libera](https://github.com/sebleedelisle/libera-laser) if
possible, and pointed to
[Libera Link](https://github.com/sebleedelisle/libera-link).

| | Libera | Libera Link |
|---|---|---|
| What it is | C++17 library that finds and streams to laser controllers | App that shares lasers on one computer with others over the network |
| Controllers | Ether Dream, Helios (USB and network), IDN, LaserCube (USB and network), LightSpace Net, multichannel audio | Whatever Libera supports |
| Licence | MIT | GPL-3.0 |
| Platforms | Windows, macOS, Linux | Windows, macOS, Linux |

Libera has no Rust or C interface, only C++ classes. Lux forbids `unsafe` in
its own code (ADR 0001), and linking a C++ driver into the core would let a
driver crash stop the whole show.

## Decision

1. **Use Libera, in a separate program.** `lux-laser-bridge` is a small C++
   program that links Libera. The `laser` adapter starts one per laser device,
   sends it frames over a pipe and restarts it if it fails. OLA is used the
   same way: outside the core.
2. **Lux makes the pictures, Libera moves them.** Shapes, brightness and zones
   are computed in Rust, where they can be tested. Libera handles discovery,
   buffering and each controller's protocol.
3. **Dark is the default.** Lasers start disarmed, arming is always an explicit
   event, and a restart or lost controller disarms. A limiter that can only
   remove light is the last step before a frame leaves Lux.
4. **Pin the Libera commit** in `adapters/laser-bridge/CMakeLists.txt`, and
   leave Libera's plugins off, since they load third-party native code.
5. **Libera Link is optional.** Run it on a computer at the stage when USB
   lasers are too far from the Lux machine. Lux sees its lasers as normal
   network controllers, so there is nothing extra to build, and its GPL code
   stays out of Lux.
6. **The controller is ILDAWaveX16V2, reached as an Ether Dream.** On 2026-12-25
   Steve chose our fork of
   [ILDAWaveX16V2](https://github.com/silverXnoise/ILDAWaveX16V2), changed where
   Lux needs it. It replaces an earlier plan to build on
   [GalvOS](https://github.com/silverXnoise/GalvOS), whose firmware needed a fix
   before it could show Lux's output. Lux gets no driver for the board. Changes
   go in the fork, because its firmware is GPL-3.0.

## Consequences

- Laser support needs a C++ compiler and CMake once, to build the bridge. The
  rest of Lux builds without them.
- `lux-laser-sim` stands in for an Ether Dream, so CI runs the full path from
  show file to laser output on Linux and Windows.
- One bridge per laser keeps faults apart. Two USB lasers on one machine means
  two bridges sharing the USB bus, which still needs a test on hardware.
- Lux adds about 50 ms of buffering by default (`latency_ms`). Lining lasers
  up with video needs per-output delays, planned for Phase 7 (#61).
- ILDAWaveX16V2's published network code works with Lux in a test on a
  computer. It has not been tried on a board. The changes Lux wants are about
  going dark reliably, not about drawing (#67).
- We make our own board, laid out in KiCad from the published schematic, so
  arm, stop, shutter and interlock wiring can be built in (#67). The switch that
  cuts the laser's power still belongs in the projector.
