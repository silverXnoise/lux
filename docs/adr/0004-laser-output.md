# ADR 0004: Laser output through Libera

- **Status:** Proposed (Phase 2, issue #58)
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
6. **The planned controller is GalvOS, reached as an Ether Dream.** Steve has no
   controller yet and plans to build one from
   [GalvOS](https://github.com/silverXnoise/GalvOS). Lux gets no GalvOS driver.
   Its Ether Dream support is fixed in its own firmware instead, which also
   makes it work with other laser software. Its other network input, on TCP port
   7768, is its own format that Libera does not know. GalvOS is GPL-3.0, so its
   code stays in its own repository.

## Consequences

- Laser support needs a C++ compiler and CMake once, to build the bridge. The
  rest of Lux builds without them.
- `lux-laser-sim` stands in for an Ether Dream, so CI runs the full path from
  show file to laser output on Linux and Windows.
- One bridge per laser keeps faults apart. Two USB lasers on one machine means
  two bridges sharing the USB bus, which still needs a test on hardware.
- Lux adds about 50 ms of buffering by default (`latency_ms`). Lining lasers
  up with video needs per-output delays, planned for Phase 7 (#61).
- GalvOS can't show Lux's output until its firmware is fixed. A draft fix works
  with Lux on a computer, but has not been compiled for the ESP32 or run on a
  board. [ILDAWaveX16V2](https://github.com/silverXnoise/ILDAWaveX16V2) works
  unmodified in the same test, so it is the fallback and a source of ideas:
  wired Ethernet, a separate timing chip and a scanner speed limit.
- GalvOS draws about 20,000 points a second, not 30,000. Large pictures such as
  the cube outlines (#60) need fewer points, faster scanners or more lasers.
