# Fixtures: fixture definitions and patching

Every real-world fixture maps channel values onto behavior: channel 1 might be
intensity, channels 2–4 color, channel 5 strobe speed. A **fixture definition**
describes a fixture *type*; a **patch** places fixture *instances* on DMX
universes and hands out absolute channel addresses.

## Fixture definitions

`lux-core::fixture::FixtureDefinition`:

- `channels`: map of channel key → [`Channel`] (kind, optional color, and for
  fine channels the coarse channel it refines).
- `modes`: map of mode name → ordered channel slots. A `None` slot is a void
  slot — unused on the wire but still occupying an address.
- `bit_depth(key)`: 8 bit coarse, 16 bit with one fine channel, and so on.

## Patching

`lux-core::fixture::Patch` takes fixture definitions plus `FixturePatch`
entries (id, definition, mode, universe, 1-based start address) and validates:

- ids are unique and lowercase (`a-z`, `0-9`, `-`, `_`),
- the definition and mode exist,
- the channel range fits in `1..=512` on its universe,
- no two fixtures overlap on the same universe.

`patch.address(fixture_id, channel_key)` resolves to `(universe, address)`,
ready to feed `/dmx/out/...` events.

## Open Fixture Library import

`lux-core::ofl::parse` (and `load`) import OFL fixture JSON:

- `availableChannels` with `type`, `color` / `colors` and
  `fineChannelAliases` are parsed; unknown fields are ignored.
- Mode slots may be a channel key, `null` (void), or an inline
  `insertChannel`; `repeat` slots are not supported — flatten the mode first.
- The first `fineChannelAliases` entry is the 16-bit fine channel of its
  coarse channel.

The CLI validates a definition and lists its modes:

```console
$ lux fixture downloads/generic-dimmer.ofl.json
ok: Generic Dimmer (1 categories, 1 channels, 1 modes)
  1-channel: 1 channels: dimmer
```

## Scope note

Show files do not carry `fixtures:`/`patch:` sections yet; the cue engine
(LUX-19) will consume `Patch` when scenes and cue lists land.
