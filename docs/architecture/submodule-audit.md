# Submodule audit (Phase 1, issue #4)

_2026-12-21. Assumes ADR 0001 (Python core) and ADR 0002 (in-process bus, OSC
on the wire)._

Lux talks to hardware through its own adapters, so most of `inc/` is either a
**runtime dependency** (installed, not vendored) or **reference material**.
Vendoring large C++ apps as submodules slows every clone and CI run without
being built or imported.

| Submodule | Upstream | Lang / licence | Upstream activity | Verdict | Why |
|---|---|---|---|---|---|
| `inc/ola` | OpenLightingProject/ola | C++ / LGPL+GPL | Active (Oct 2026) | **Keep as dependency, drop submodule** | DMX/Art-Net/sACN output via `olad` and its Python client is the Phase 1 DMX path. Install from the OS package (`apt install ola ola-python`, Homebrew `ola`); keep the fork only for patches. |
| `inc/midimonster` | cbdevnet/midimonster | C / BSD-2 | Slow | **Drop submodule, optional external tool** | Overlaps Lux's MIDI/OSC/Art-Net adapters. Still handy as a standalone bridge for odd protocols; run it beside Lux over OSC if needed. (Fork not readable from this session; verdict based on upstream.) |
| `inc/PyDMXControl` | MattIPv4/PyDMXControl | Python / GPL-3.0 | Stale (last push Feb 2024) | **Replace, keep as reference until P2** | Targets OpenDMX/uDMX USB dongles directly; its fixture profiles and effects overlap what Lux builds in Phase 2. Borrow ideas, don't depend on it. |
| `inc/luxpy` | ksmet1977/luxpy | Python / GPL-3.0 | Active (Oct 2026) | **Keep as dependency (PyPI), drop submodule** | Colour science for Phase 2 (gamut, CCT, per-fixture white balance). Install `luxpy` from PyPI (1.12.x). |
| `inc/cedarserver` | cedarproject/cedarserver | JS (Meteor) / MIT | Stale (2021) | **Drop** | Unmaintained; different stack. Skim for Phase 7 multi-screen ideas only. |
| `inc/glight` | aroffringa/glight | C++ (GTK) / GPL-3.0 | Active (Dec 2026) | **Drop submodule, reference** | A full desktop console. Useful ideas for beat-following and audio-reactive effects (Phase 4), not something Lux links against. |
| `inc/qlcplus` | mcallegari/qlcplus | C++ (Qt) / Apache-2.0 | Active (Dec 2026) | **Drop submodule, interop target** | Lux won't embed it. QXF fixture definitions and OLA output make QLC+ a useful backup console and test bench; fixture import goes through Open Fixture Library (Phase 2), which exports QLC+ formats. |

## Licence note

luxpy and PyDMXControl are GPL-3.0. Importing GPL-3.0 code into the Lux core
means a distributed Lux must be GPL-3.0-compatible. That's fine for a private
rig (current README stance); pick a project licence before any public release.

## Follow-up (not done in this PR)

Removing submodules changes every existing clone, so it's a separate,
reviewable change once these verdicts are agreed:

1. `git rm` the submodules marked **drop** and update `.gitmodules`.
2. Add `ola`/`luxpy` install steps to `docs/dev-setup.md` (issue #3).
3. Keep links to the forks in `docs/architecture/references.md`.
