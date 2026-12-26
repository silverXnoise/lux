# Bus address conventions

All bus events use OSC-style addresses (ADR 0002). Subscribers can use OSC
patterns (`*`, `?`, `[..]`, `{a,b}`) plus the Lux extension `/...` for "this
prefix and everything under it".

## Clock (`lux_core::clock`)

| Address | Args | When |
|---|---|---|
| `/clock/tick` | `ticks` | every tick (24 per quarter note) |
| `/clock/beat` | `beat bar beat_in_bar` | each quarter note (0-based) |
| `/clock/bar` | `bar` | each downbeat |
| `/clock/start` · `/clock/stop` · `/clock/continue` | — | transport |
| `/clock/tempo` | `bpm` | tempo change |

## Adapter prefixes

| Prefix | Owner |
|---|---|
| `/midi/in/<device>/...`, `/midi/out/<device>/...` | MIDI adapter |
| `/osc/in/<device>/...`, `/osc/out/<device>/...` | OSC adapter |
| `/dmx/out/<device>/<channel>` | OLA, sACN and Art-Net adapters ([dmx.md](../dmx.md)) |
| `/dmx/out/<device>/<universe>/<channel>` | sACN and Art-Net adapters |
| `/laser/out/<device>/...`, `/laser/in/<device>/...` | Laser adapter ([lasers.md](../lasers.md)) |
| `/log/out/<device>/...` | Log adapter |
| `/lux/...` | Reserved for the core (show runner, cues, status); not used yet |
