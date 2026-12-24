# Submodule audit (Phase 1, issue #4)

_2026-12-21, revised after ADR 0001 moved the core to Rust. Assumes ADR 0002
(in-process bus, OSC on the wire)._

Lux talks to hardware through its own adapters, so most of `inc/` is either a
**runtime dependency** (installed, not vendored) or **reference material**.
Vendoring large C++ apps as submodules slows every clone and CI run without
being built or imported.

| Submodule | Upstream | Lang / licence | Upstream activity | Verdict | Why |
|---|---|---|---|---|---|
| `inc/ola` | OpenLightingProject/ola | C++ / LGPL+GPL | Active (Oct 2026) | **Keep as external service, drop submodule** | Phase 1 DMX path: Lux talks to `olad` over its HTTP API, so OLA handles USB DMX dongles and many protocols without linking C++ into the core. Install from the OS package (`apt install ola`, Homebrew `ola`). Native sACN/Art-Net output in Rust can come later to cut a hop. |
| `inc/midimonster` | cbdevnet/midimonster | C / BSD-2 | Slow | **Drop submodule, optional external tool** | Overlaps Lux's MIDI/OSC/Art-Net adapters. Still handy as a standalone bridge for odd protocols; run it beside Lux over OSC if needed. (Fork not readable from this session; verdict based on upstream.) |
| `inc/PyDMXControl` | MattIPv4/PyDMXControl | Python / GPL-3.0 | Stale (last push Feb 2024) | **Drop** | Python, so it can't be used by the Rust core, and stale. Its fixture/effect ideas are covered by Phase 2. |
| `inc/luxpy` | ksmet1977/luxpy | Python / GPL-3.0 | Active (Oct 2026) | **Drop submodule, reference for Phase 2** | Colour science (gamut, CCT, white balance) is still needed, but in Rust: use the `palette` crate and port the few luxpy routines Phase 2 needs. luxpy stays useful offline for checking results. |
| `inc/cedarserver` | cedarproject/cedarserver | JS (Meteor) / MIT | Stale (2021) | **Drop** | Unmaintained; different stack. Skim for Phase 7 multi-screen ideas only. |
| `inc/glight` | aroffringa/glight | C++ (GTK) / GPL-3.0 | Active (Dec 2026) | **Drop submodule, reference** | A full desktop console. Useful ideas for beat-following and audio-reactive effects (Phase 4), not something Lux links against. |
| `inc/qlcplus` | mcallegari/qlcplus | C++ (Qt) / Apache-2.0 | Active (Dec 2026) | **Drop submodule, interop target** | Lux won't embed it. QXF fixture definitions and OLA output make QLC+ a useful backup console and test bench; fixture import goes through Open Fixture Library (Phase 2), which exports QLC+ formats. |
| `inc/GalvOS` | Andre1Becker/GalvOS | C++ (ESP32-S3) / GPL-3.0, hardware CERN-OHL-S | Beta | **Keep as hardware reference** | Added 2026-12-24 at Steve's request. The base for the laser controller Steve plans to build. Lux never links it: it talks to the finished controller over the network through Libera. Needs a firmware fix first, see [ADR 0004](../adr/0004-laser-output.md). |
| `inc/ILDAWaveX16V2` | stanleyprojects/ildawavex16v2 | C (ESP32-S3 + RP2354) / GPL-3.0 firmware, schematic in the repo, board order files on PCBWay | Firmware 0.2.0 (Oct 2026) | **Keep as hardware reference** | Added 2026-12-24 at Steve's request. A second laser controller whose network code already works with Lux in a computer test. Useful to compare with, and to borrow from, while building the GalvOS one. |

## Licence note

With the Rust core nothing GPL is linked in: OLA runs as a separate process.
GalvOS and
ILDAWaveX16V2 run on their own boards, so their GPL code stays out of Lux too.
Porting routines from luxpy (GPL-3.0) would carry its licence, so prefer
clean-room implementations from the published colour science. Pick a project
licence before any public release.

## Follow-up (not done in this PR)

Removing submodules changes every existing clone, so it's a separate,
reviewable change once these verdicts are agreed:

1. `git rm` the submodules marked **drop** and update `.gitmodules`.
2. Add the `ola` install step to `docs/dev-setup.md` (issue #3).
3. Keep links to the forks in `docs/architecture/references.md`.
