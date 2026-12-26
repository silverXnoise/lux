# ADR 0002: Event bus and IPC

- **Status:** Accepted, merged 2026-12-21 (Phase 1, issue #2)
- **Date:** 2026-12-21 (revised for Rust, ADR 0001)

## Context

Every input (MIDI, OSC, Ableton, custom devices, audio analysis) and every
output (DMX, MIDI out, OSC out, video) talks to the core through an adapter.
The core needs one way to route messages between them that:

- never blocks the clock when an adapter is slow or dead,
- is easy to inspect and log while debugging a show,
- maps naturally onto OSC, which Ableton bridges, TouchOSC and many visual
  tools already speak.

Options considered: an in-process pub/sub bus with OSC-style addresses; OSC
over UDP between processes; ZeroMQ pub/sub; MQTT; NATS.

## Decision

1. **Inside the core:** an in-process pub/sub bus on tokio. Every message is
   an `Event { address, args, ts, origin, source }` where `address` is an
   OSC-style path such as `/midi/in/push2/note/36` or `/dmx/out/1/12` and
   `args` are OSC-like values (int, float, string, bool). Subscribers
   register address patterns (OSC wildcards `*`, `?`, `[..]`, `{a,b}`). Each
   subscriber gets its own bounded queue; when a queue is full the oldest
   event is dropped and counted, so a stuck adapter can't stall the bus.
   Publishing never awaits.
2. **Between processes and external tools:** plain OSC over UDP, using the
   same addresses. An OSC adapter mirrors selected bus prefixes in and out.
3. **ZeroMQ is deferred** until Lux needs multiple core processes or a backup
   machine (Phase 8 failover). The `Event` shape is kept serialisable so
   adding it later is an adapter, not a rewrite.

## Consequences

- No broker to install or run on stage.
- One address scheme for logs, show files, OSC remotes and debugging tools.
- OSC over UDP is lossy; anything that must arrive (cue GO from a remote) gets
  an application-level ack in the OSC adapter. _Not built yet._
- Address naming conventions are documented in `docs/architecture/addresses.md`
  as adapters are written.
