//! Fixture definitions and universe patching.
//!
//! A [`FixtureDefinition`] describes one fixture type: the channels it
//! exposes and the modes (channel orders) it can run in. A [`Patch`] places
//! fixture instances on DMX universes, hands out absolute channel addresses
//! and rejects overlaps or placements past channel 512.
//!
//! Definitions can be written in Rust or imported from Open Fixture Library
//! JSON with [`crate::ofl`].

use std::collections::BTreeMap;
use std::fmt;

/// Channels per DMX universe; addresses are 1-based, `1..=UNIVERSE_CHANNELS`.
pub const UNIVERSE_CHANNELS: u16 = 512;

/// What a channel controls.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub enum ChannelKind {
    Intensity,
    Color,
    Pan,
    Tilt,
    Zoom,
    Strobe,
    Gobo,
    Speed,
    Effect,
    Other,
}

/// One channel of a fixture definition.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Channel {
    pub kind: ChannelKind,
    /// For color channels: `red`, `green`, `blue`, `amber`, ...
    pub color: Option<String>,
    /// For fine channels: the coarse channel this channel refines.
    pub fine_of: Option<String>,
}

impl Channel {
    pub fn new(kind: ChannelKind) -> Self {
        Self {
            kind,
            color: None,
            fine_of: None,
        }
    }

    pub fn color(mut self, color: impl Into<String>) -> Self {
        self.color = Some(color.into());
        self
    }

    pub fn fine_of(mut self, coarse: impl Into<String>) -> Self {
        self.fine_of = Some(coarse.into());
        self
    }
}

/// One mode of a fixture: an ordered list of channel slots.
///
/// A `None` slot is a void slot — an unused channel the fixture still
/// occupies on the wire.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Mode {
    pub slots: Vec<Option<String>>,
}

impl Mode {
    /// Number of channels the mode occupies on the wire.
    pub fn channel_count(&self) -> usize {
        self.slots.len()
    }

    /// 0-based offset for every slot, aligned with [`Mode::slots`].
    pub fn offsets(&self) -> Vec<Option<u16>> {
        self.slots
            .iter()
            .enumerate()
            .map(|(i, slot)| slot.as_ref().map(|_| i as u16))
            .collect()
    }

    /// 0-based offset of a channel key, or `None` if the mode does not use it.
    pub fn offset(&self, key: &str) -> Option<u16> {
        self.slots
            .iter()
            .position(|slot| slot.as_deref() == Some(key))
            .map(|i| i as u16)
    }
}

/// A fixture type: channels plus the modes it can run in.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct FixtureDefinition {
    pub name: String,
    pub short_name: Option<String>,
    pub categories: Vec<String>,
    /// Channels by key. Mode slots reference these keys.
    pub channels: BTreeMap<String, Channel>,
    /// Modes by name.
    pub modes: BTreeMap<String, Mode>,
}

impl FixtureDefinition {
    pub fn mode(&self, name: &str) -> Option<&Mode> {
        self.modes.get(name)
    }

    /// Resolution of a channel in bits: coarse channels are 8 bit, one fine
    /// channel 16 bit, two fine channels 24 bit, and so on.
    pub fn bit_depth(&self, key: &str) -> u8 {
        let fine = self
            .channels
            .values()
            .filter(|c| c.fine_of.as_deref() == Some(key))
            .count() as u8;
        8 * (fine + 1)
    }

    /// The coarse channel of a key: the key itself, or for a fine channel the
    /// channel it refines.
    pub fn coarse_of<'a>(&'a self, key: &'a str) -> Option<&'a str> {
        match self.channels.get(key) {
            Some(c) if c.fine_of.is_some() => c.fine_of.as_deref(),
            Some(_) => Some(key),
            None => None,
        }
    }

    fn validate(&self) -> Result<(), DefinitionError> {
        if self.name.trim().is_empty() {
            return Err(DefinitionError::EmptyName);
        }
        if self.modes.is_empty() {
            return Err(DefinitionError::NoModes);
        }
        for (mode_name, mode) in &self.modes {
            let e = |msg: String| DefinitionError::InvalidMode {
                mode: mode_name.clone(),
                msg,
            };
            if mode_name.trim().is_empty() {
                return Err(e("mode name must not be empty".into()));
            }
            if mode.slots.is_empty() {
                return Err(e("needs at least one channel slot".into()));
            }
            if mode.slots.len() > usize::from(UNIVERSE_CHANNELS) {
                return Err(e(format!(
                    "uses {} channels, more than the universe limit of {UNIVERSE_CHANNELS}",
                    mode.slots.len()
                )));
            }
            for key in mode.slots.iter().flatten() {
                if !self.channels.contains_key(key) {
                    return Err(e(format!("references unknown channel {key:?}")));
                }
            }
        }
        for (key, channel) in &self.channels {
            let e = |msg: String| DefinitionError::InvalidChannel {
                key: key.clone(),
                msg,
            };
            if key.trim().is_empty() {
                return Err(e("channel key must not be empty".into()));
            }
            if let Some(coarse) = &channel.fine_of {
                match self.channels.get(coarse) {
                    None => {
                        return Err(e(format!(
                            "is a fine channel of unknown channel {coarse:?}"
                        )));
                    }
                    Some(c) if c.fine_of.is_some() => {
                        return Err(e(format!(
                            "is a fine channel of {coarse:?}, which is itself a fine channel"
                        )));
                    }
                    Some(_) => {}
                }
            }
        }
        Ok(())
    }
}

#[derive(Debug, thiserror::Error)]
pub enum DefinitionError {
    #[error("definition name must not be empty")]
    EmptyName,
    #[error("a definition needs at least one mode")]
    NoModes,
    #[error("mode {mode:?}: {msg}")]
    InvalidMode { mode: String, msg: String },
    #[error("channel {key:?}: {msg}")]
    InvalidChannel { key: String, msg: String },
}

/// One fixture instance placed on a universe.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FixturePatch {
    /// Instance id, unique across the patch.
    pub id: String,
    /// Key of the [`FixtureDefinition`] to use.
    pub definition: String,
    pub mode: String,
    pub universe: u16,
    /// 1-based start address of the first channel.
    pub address: u16,
}

/// A [`FixturePatch`] that survived validation: absolute addresses resolved.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PatchedFixture {
    pub id: String,
    pub definition: String,
    pub mode: String,
    pub universe: u16,
    pub start: u16,
    /// Absolute address of every slot, aligned with the mode's slots. `None`
    /// slots are void and still count towards the occupied range.
    pub slots: Vec<Option<u16>>,
}

impl PatchedFixture {
    /// Last occupied address.
    pub fn end(&self) -> u16 {
        self.start + self.slots.len() as u16 - 1
    }
}

#[derive(Debug, thiserror::Error)]
pub enum PatchError {
    #[error("definition {definition:?} is not loaded")]
    UnknownDefinition { definition: String },
    #[error("fixture {id}: mode {mode:?} is not defined by {definition:?}")]
    UnknownMode {
        id: String,
        definition: String,
        mode: String,
    },
    #[error("fixture {id}: start address must be at least 1, got {address}")]
    AddressTooLow { id: String, address: u16 },
    #[error(
        "fixture {id}: channels {start}..={end} run past channel {limit} on universe {universe}"
    )]
    OutOfRange {
        id: String,
        universe: u16,
        start: u16,
        end: u16,
        limit: u16,
    },
    #[error(
        "fixture {id}: channels {start}..={end} on universe {universe} overlap {other} ({other_start}..={other_end})"
    )]
    Overlap {
        id: String,
        universe: u16,
        start: u16,
        end: u16,
        other: String,
        other_start: u16,
        other_end: u16,
    },
    #[error("duplicate fixture id {id:?}")]
    DuplicateId { id: String },
    #[error("definition {definition:?}: {source}")]
    InvalidDefinition {
        definition: String,
        source: DefinitionError,
    },
    #[error("fixture id {id:?}: {msg}")]
    InvalidId { id: String, msg: String },
}

/// Fixture instances placed on DMX universes, validated and resolved.
#[derive(Debug, Clone, Default)]
pub struct Patch {
    definitions: BTreeMap<String, FixtureDefinition>,
    fixtures: Vec<PatchedFixture>,
    by_id: BTreeMap<String, usize>,
}

impl Patch {
    /// Validate every patch entry against its definition and resolve
    /// absolute addresses. Overlapping fixtures on the same universe and
    /// placements past channel 512 are rejected.
    pub fn new(
        definitions: BTreeMap<String, FixtureDefinition>,
        patches: impl IntoIterator<Item = FixturePatch>,
    ) -> Result<Self, PatchError> {
        let mut used: BTreeMap<u16, Vec<(u16, u16, String)>> = BTreeMap::new();
        let mut fixtures = Vec::new();
        let mut by_id = BTreeMap::new();

        for p in patches {
            if by_id.contains_key(&p.id) {
                return Err(PatchError::DuplicateId { id: p.id });
            }
            if !valid_fixture_id(&p.id) {
                return Err(PatchError::InvalidId {
                    id: p.id.clone(),
                    msg: "use lowercase letters, digits, - and _".into(),
                });
            }
            let def =
                definitions
                    .get(&p.definition)
                    .ok_or_else(|| PatchError::UnknownDefinition {
                        definition: p.definition.clone(),
                    })?;
            def.validate()
                .map_err(|source| PatchError::InvalidDefinition {
                    definition: p.definition.clone(),
                    source,
                })?;
            let mode = def
                .modes
                .get(&p.mode)
                .ok_or_else(|| PatchError::UnknownMode {
                    id: p.id.clone(),
                    definition: p.definition.clone(),
                    mode: p.mode.clone(),
                })?;
            if p.address == 0 {
                return Err(PatchError::AddressTooLow {
                    id: p.id.clone(),
                    address: p.address,
                });
            }
            let start = p.address;
            let end = start + mode.channel_count() as u16 - 1;
            if end > UNIVERSE_CHANNELS {
                return Err(PatchError::OutOfRange {
                    id: p.id.clone(),
                    universe: p.universe,
                    start,
                    end,
                    limit: UNIVERSE_CHANNELS,
                });
            }
            let occupied = used.entry(p.universe).or_default();
            for (other_start, other_end, other) in occupied.iter() {
                if start <= *other_end && *other_start <= end {
                    return Err(PatchError::Overlap {
                        id: p.id.clone(),
                        universe: p.universe,
                        start,
                        end,
                        other: other.clone(),
                        other_start: *other_start,
                        other_end: *other_end,
                    });
                }
            }
            occupied.push((start, end, p.id.clone()));

            let slots = mode
                .offsets()
                .into_iter()
                .map(|off| off.map(|off| start + off))
                .collect();
            by_id.insert(p.id.clone(), fixtures.len());
            fixtures.push(PatchedFixture {
                id: p.id,
                definition: p.definition,
                mode: p.mode,
                universe: p.universe,
                start,
                slots,
            });
        }

        Ok(Self {
            definitions,
            fixtures,
            by_id,
        })
    }

    pub fn definitions(&self) -> &BTreeMap<String, FixtureDefinition> {
        &self.definitions
    }

    pub fn fixtures(&self) -> &[PatchedFixture] {
        &self.fixtures
    }

    pub fn fixture(&self, id: &str) -> Option<&PatchedFixture> {
        self.by_id.get(id).map(|&i| &self.fixtures[i])
    }

    /// The definition a patched fixture was built from.
    pub fn definition_of(&self, fixture: &PatchedFixture) -> Option<&FixtureDefinition> {
        self.definitions.get(&fixture.definition)
    }

    /// Absolute address of a fixture's channel key: `(universe, address)`.
    pub fn address(&self, fixture: &str, channel: &str) -> Option<(u16, u16)> {
        let f = self.fixture(fixture)?;
        let def = self.definitions.get(&f.definition)?;
        let off = def.modes.get(&f.mode)?.offset(channel)?;
        Some((f.universe, f.start + off))
    }
}

impl fmt::Display for Patch {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        for fx in &self.fixtures {
            writeln!(
                f,
                "{}\t{}\tmode {}\tuniverse {}\tch {}..={}",
                fx.id,
                fx.definition,
                fx.mode,
                fx.universe,
                fx.start,
                fx.end()
            )?;
        }
        Ok(())
    }
}

/// Fixture ids follow the same rules as device names in show files.
pub fn valid_fixture_id(id: &str) -> bool {
    let mut chars = id.chars();
    chars
        .next()
        .is_some_and(|c| c.is_ascii_lowercase() || c.is_ascii_digit())
        && chars.all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '_' || c == '-')
}

#[cfg(test)]
mod tests {
    use super::*;

    fn dimmer() -> FixtureDefinition {
        let mut channels = BTreeMap::new();
        channels.insert("dimmer".into(), Channel::new(ChannelKind::Intensity));
        let mut modes = BTreeMap::new();
        modes.insert(
            "1-ch".into(),
            Mode {
                slots: vec![Some("dimmer".into())],
            },
        );
        FixtureDefinition {
            name: "Generic Dimmer".into(),
            short_name: None,
            categories: vec!["Dimmer".into()],
            channels,
            modes,
        }
    }

    fn moving() -> FixtureDefinition {
        let mut channels = BTreeMap::new();
        channels.insert("pan".into(), Channel::new(ChannelKind::Pan));
        channels.insert(
            "pan fine".into(),
            Channel::new(ChannelKind::Pan).fine_of("pan"),
        );
        channels.insert("tilt".into(), Channel::new(ChannelKind::Tilt));
        channels.insert("dimmer".into(), Channel::new(ChannelKind::Intensity));
        let mut modes = BTreeMap::new();
        modes.insert(
            "4-ch".into(),
            Mode {
                slots: vec![
                    Some("pan".into()),
                    None,
                    Some("tilt".into()),
                    Some("pan fine".into()),
                ],
            },
        );
        FixtureDefinition {
            name: "Moving Head".into(),
            short_name: Some("MH".into()),
            categories: vec!["Moving head".into()],
            channels,
            modes,
        }
    }

    fn defs() -> BTreeMap<String, FixtureDefinition> {
        BTreeMap::from([
            ("dimmer".to_string(), dimmer()),
            ("moving".to_string(), moving()),
        ])
    }

    fn patch(patches: Vec<FixturePatch>) -> Result<Patch, PatchError> {
        Patch::new(defs(), patches)
    }

    #[test]
    fn resolves_addresses_including_void_slots() {
        let p = patch(vec![FixturePatch {
            id: "mh1".into(),
            definition: "moving".into(),
            mode: "4-ch".into(),
            universe: 1,
            address: 10,
        }])
        .unwrap();
        let fx = p.fixture("mh1").unwrap();
        assert_eq!(fx.slots, vec![Some(10), None, Some(12), Some(13)]);
        assert_eq!(fx.end(), 13);
        assert_eq!(p.address("mh1", "pan"), Some((1, 10)));
        assert_eq!(p.address("mh1", "pan fine"), Some((1, 13)));
        assert_eq!(p.address("mh1", "tilt"), Some((1, 12)));
        assert_eq!(p.address("mh1", "dimmer"), None);
        assert_eq!(p.address("ghost", "dimmer"), None);
    }

    #[test]
    fn rejects_overlaps_and_out_of_range() {
        let base = |addr| FixturePatch {
            id: "d1".into(),
            definition: "dimmer".into(),
            mode: "1-ch".into(),
            universe: 1,
            address: addr,
        };
        assert!(patch(vec![base(5), base(5)]).is_err());
        assert!(patch(vec![base(512), base(512)]).is_err());
        assert!(patch(vec![base(0)]).is_err());

        let spread = |id: &str, addr| FixturePatch {
            id: id.into(),
            definition: "moving".into(),
            mode: "4-ch".into(),
            universe: 1,
            address: addr,
        };
        // 510..=513 runs past channel 512.
        assert!(matches!(
            patch(vec![spread("mh1", 510)]),
            Err(PatchError::OutOfRange { .. })
        ));
        // 100..=103 and 103..=106 overlap.
        assert!(matches!(
            patch(vec![spread("mh1", 100), spread("mh2", 103)]),
            Err(PatchError::Overlap { .. })
        ));
        // Same addresses on a different universe are fine.
        let mut patches = vec![spread("mh1", 100)];
        patches.push(FixturePatch {
            universe: 2,
            ..spread("mh2", 100)
        });
        assert!(patch(patches).is_ok());
    }

    #[test]
    fn rejects_bad_ids_and_unknown_references() {
        assert!(matches!(
            patch(vec![FixturePatch {
                id: "Bad Id".into(),
                definition: "dimmer".into(),
                mode: "1-ch".into(),
                universe: 1,
                address: 1,
            }]),
            Err(PatchError::InvalidId { .. })
        ));
        assert!(matches!(
            patch(vec![FixturePatch {
                id: "d1".into(),
                definition: "ghost".into(),
                mode: "1-ch".into(),
                universe: 1,
                address: 1,
            }]),
            Err(PatchError::UnknownDefinition { .. })
        ));
        assert!(matches!(
            patch(vec![FixturePatch {
                id: "d1".into(),
                definition: "dimmer".into(),
                mode: "nope".into(),
                universe: 1,
                address: 1,
            }]),
            Err(PatchError::UnknownMode { .. })
        ));
    }

    #[test]
    fn validates_definitions() {
        let d = FixtureDefinition {
            modes: BTreeMap::new(),
            ..dimmer()
        };
        assert!(matches!(d.validate(), Err(DefinitionError::NoModes)));

        let mut modes = BTreeMap::new();
        modes.insert(
            "1-ch".into(),
            Mode {
                slots: vec![Some("ghost".into())],
            },
        );
        let d = FixtureDefinition { modes, ..dimmer() };
        assert!(matches!(
            d.validate(),
            Err(DefinitionError::InvalidMode { .. })
        ));
    }

    #[test]
    fn bit_depth_counts_fine_channels() {
        let m = moving();
        assert_eq!(m.bit_depth("pan"), 16);
        assert_eq!(m.bit_depth("tilt"), 8);
        assert_eq!(m.coarse_of("pan fine"), Some("pan"));
        assert_eq!(m.coarse_of("pan"), Some("pan"));
        assert_eq!(m.coarse_of("nope"), None);
    }

    #[test]
    fn display_lists_fixtures() {
        let p = patch(vec![FixturePatch {
            id: "d1".into(),
            definition: "dimmer".into(),
            mode: "1-ch".into(),
            universe: 1,
            address: 1,
        }])
        .unwrap();
        assert_eq!(
            p.to_string(),
            "d1\tdimmer\tmode 1-ch\tuniverse 1\tch 1..=1\n"
        );
    }
}
