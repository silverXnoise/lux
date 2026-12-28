//! Open Fixture Library (OFL) JSON import.
//!
//! Parses the OFL fixture JSON format (see
//! <https://open-fixture-library.org>) into a [`FixtureDefinition`]. The
//! parser is tolerant of unknown fields — OFL carries a lot of metadata Lux
//! does not need — but strict about the parts Lux uses: every channel a mode
//! references must exist, and unsupported matrix features fail with a clear
//! error instead of silently producing wrong patches.
//!
//! Supported OFL features:
//!
//! - `availableChannels` with `type`, `color` / `colors` and
//!   `fineChannelAliases` (channel types live at the top level or under a
//!   single `capability` object).
//! - `matrix` with `pixelCount` and `pixelGroups`, plus `templateChannels`
//!   containing `$pixelKey`. Templates materialize one channel per pixel key
//!   and per pixel-group key (e.g. `Dimmer $pixelKey` becomes `Dimmer 1`,
//!   `Dimmer 2`, ... and, with a `Master` group, `Dimmer Master`).
//! - Mode channel slots: a channel key, `null` (void slot), or an
//!   `insert` block with `repeatFor: eachPixelXYZ` and `channelOrder`
//!   `perPixel` or `perChannel`.
//!
//! Not supported (rejected with an error): `pixelKeyLayout`, `repeatFor`
//! values other than `eachPixelXYZ`, and template placeholders other than
//! `$pixelKey`.

use std::collections::BTreeMap;
use std::path::Path;

use serde_json::Value;

use crate::fixture::{Channel, ChannelKind, FixtureDefinition, Mode};

#[derive(Debug, thiserror::Error)]
pub enum ImportError {
    #[error("invalid fixture JSON: {0}")]
    Json(#[from] serde_json::Error),
    #[error("{context}: {msg}")]
    Invalid { context: String, msg: String },
    #[error("{context}: {msg}")]
    Unsupported { context: String, msg: String },
}

fn invalid(context: &str, msg: impl Into<String>) -> ImportError {
    ImportError::Invalid {
        context: context.to_owned(),
        msg: msg.into(),
    }
}

fn unsupported(context: &str, msg: impl Into<String>) -> ImportError {
    ImportError::Unsupported {
        context: context.to_owned(),
        msg: msg.into(),
    }
}

/// Parse an OFL fixture definition from JSON text.
pub fn parse(json: &str) -> Result<FixtureDefinition, ImportError> {
    let v: Value = serde_json::from_str(json)?;
    from_value(&v)
}

/// Load and parse an OFL fixture definition from a JSON file.
pub fn load(path: impl AsRef<Path>) -> Result<FixtureDefinition, ImportError> {
    let text = std::fs::read_to_string(path.as_ref()).map_err(|e| ImportError::Invalid {
        context: path.as_ref().display().to_string(),
        msg: e.to_string(),
    })?;
    parse(&text)
}

fn from_value(v: &Value) -> Result<FixtureDefinition, ImportError> {
    let obj = v
        .as_object()
        .ok_or_else(|| invalid("", "expected a JSON object"))?;
    let name = obj
        .get("name")
        .and_then(Value::as_str)
        .unwrap_or_default()
        .trim()
        .to_owned();
    if name.is_empty() {
        return Err(invalid("", "fixture has no name"));
    }

    let mut pixel_keys = materialize_pixel_keys(obj)?;
    // Pixel groups materialize channels of their own (e.g. `Dimmer Master`):
    // each group key is used in place of `$pixelKey` in template channels.
    if let Some(groups) = obj
        .get("matrix")
        .and_then(|m| m.get("pixelGroups"))
        .and_then(Value::as_object)
    {
        for group in groups.keys() {
            pixel_keys.push(group.clone());
        }
    }
    let mut channels = BTreeMap::new();

    // `availableChannels`: plain, non-matrix channels keyed by channel key.
    if let Some(available) = obj.get("availableChannels").and_then(Value::as_object) {
        for (key, ch) in available {
            let (kind, color) = channel_kind(key, ch)?;
            channels.insert(
                key.clone(),
                Channel {
                    kind,
                    color: color.clone(),
                    fine_of: None,
                },
            );
            // `fineChannelAliases` are channels that refine this one: the
            // first alias is the 16-bit fine channel, the second 24 bit, ...
            for alias in ch
                .get("fineChannelAliases")
                .and_then(Value::as_array)
                .map(|a| a.as_slice())
                .unwrap_or(&[])
            {
                let alias = alias
                    .as_str()
                    .ok_or_else(|| invalid(key, "fineChannelAliases entries must be strings"))?;
                channels.insert(
                    alias.to_owned(),
                    Channel {
                        kind,
                        color: color.clone(),
                        fine_of: Some(key.clone()),
                    },
                );
            }
        }
    }

    // `templateChannels` materialize one channel per pixel key and per
    // pixel-group key.
    if let Some(templates) = obj.get("templateChannels").and_then(Value::as_object) {
        for (key, ch) in templates {
            if !key.contains("$pixelKey") {
                return Err(unsupported(key, "template channels must contain $pixelKey"));
            }
            let (kind, color) = channel_kind(key, ch)?;
            for pixel in &pixel_keys {
                let channel_name = key.replace("$pixelKey", pixel);
                channels.insert(
                    channel_name,
                    Channel {
                        kind,
                        color: color.clone(),
                        fine_of: None,
                    },
                );
            }
        }
    }

    let mut modes = BTreeMap::new();
    let modes_json = obj
        .get("modes")
        .and_then(Value::as_array)
        .ok_or_else(|| invalid(&name, "fixture has no modes"))?;
    for m in modes_json {
        let mode_name = m
            .get("name")
            .and_then(Value::as_str)
            .unwrap_or_default()
            .trim()
            .to_owned();
        if mode_name.is_empty() {
            return Err(invalid(&name, "a mode has no name"));
        }
        let raw = m
            .get("channels")
            .and_then(Value::as_array)
            .ok_or_else(|| invalid(&mode_name, "mode has no channels"))?;
        let mut slots = Vec::with_capacity(raw.len());
        for (i, slot) in raw.iter().enumerate() {
            let context = format!("{mode_name} channel {i}");
            match slot {
                Value::Null => slots.push(None),
                Value::String(key) => {
                    if !channels.contains_key(key) {
                        return Err(invalid(
                            &context,
                            format!("references unknown channel {key:?}"),
                        ));
                    }
                    slots.push(Some(key.clone()));
                }
                Value::Object(o) if o.contains_key("insertChannel") => {
                    let ins = &o["insertChannel"];
                    let key = ins
                        .get("name")
                        .and_then(Value::as_str)
                        .unwrap_or_default()
                        .trim()
                        .to_owned();
                    if key.is_empty() {
                        return Err(invalid(&context, "insertChannel has no name"));
                    }
                    let (kind, color) = channel_kind(&context, ins)?;
                    channels.entry(key.clone()).or_insert(Channel {
                        kind,
                        color,
                        fine_of: None,
                    });
                    slots.push(Some(key));
                }
                Value::Object(o)
                    if o.get("insert").and_then(Value::as_str) == Some("matrixChannels") =>
                {
                    slots.extend(expand_insert(&context, o, &pixel_keys, &channels)?);
                }
                Value::Object(o) if o.contains_key("insert") => {
                    return Err(unsupported(
                        &context,
                        format!(
                            "insert {:?} is not supported; only \"matrixChannels\"",
                            o["insert"]
                        ),
                    ));
                }
                _ => {
                    return Err(invalid(
                        &context,
                        "not a channel, null or matrixChannels insert",
                    ));
                }
            }
        }
        if modes.insert(mode_name.clone(), Mode { slots }).is_some() {
            return Err(invalid(&name, format!("duplicate mode {mode_name:?}")));
        }
    }

    Ok(FixtureDefinition {
        name,
        short_name: obj
            .get("shortName")
            .and_then(Value::as_str)
            .map(str::to_owned),
        categories: obj
            .get("categories")
            .and_then(Value::as_array)
            .map(|a| {
                a.iter()
                    .filter_map(Value::as_str)
                    .map(str::to_owned)
                    .collect()
            })
            .unwrap_or_default(),
        channels,
        modes,
    })
}

/// Pixel keys of a fixture's `matrix`, in `eachPixelXYZ` order (X fastest).
/// Axes of length 1 are omitted from the key: a `[16, 1, 1]` matrix has keys
/// `1`..`16`, a `[8, 2, 1]` matrix `1/1`..`8/2`.
fn materialize_pixel_keys(
    obj: &serde_json::Map<String, Value>,
) -> Result<Vec<String>, ImportError> {
    let Some(matrix) = obj.get("matrix").and_then(Value::as_object) else {
        return Ok(Vec::new());
    };
    if matrix.contains_key("pixelKeyLayout") {
        return Err(unsupported(
            "matrix.pixelKeyLayout",
            "custom pixel key layouts are not supported",
        ));
    }
    let count = |axis: usize| -> u16 {
        matrix
            .get("pixelCount")
            .and_then(Value::as_array)
            .and_then(|a| a.get(axis))
            .and_then(Value::as_u64)
            .unwrap_or(1)
            .clamp(1, 4096) as u16
    };
    let (w, h, d) = (count(0), count(1), count(2));
    let mut keys = Vec::with_capacity(usize::from(w) * usize::from(h) * usize::from(d));
    for z in 1..=d {
        for y in 1..=h {
            for x in 1..=w {
                let parts: Vec<String> = [(x, w), (y, h), (z, d)]
                    .iter()
                    .filter(|(_, n)| *n > 1)
                    .map(|(i, _)| i.to_string())
                    .collect();
                keys.push(if parts.is_empty() {
                    "1".to_owned()
                } else {
                    parts.join("/")
                });
            }
        }
    }
    Ok(keys)
}

/// Expand one `matrixChannels` insert block into mode slots.
fn expand_insert(
    context: &str,
    o: &serde_json::Map<String, Value>,
    pixel_keys: &[String],
    channels: &BTreeMap<String, Channel>,
) -> Result<Vec<Option<String>>, ImportError> {
    if pixel_keys.is_empty() {
        return Err(invalid(
            context,
            "matrixChannels insert but the fixture has no matrix",
        ));
    }
    match o.get("repeatFor").and_then(Value::as_str) {
        Some("eachPixelXYZ") => {}
        Some(other) => {
            return Err(unsupported(
                context,
                format!("repeatFor {other:?} is not supported; only \"eachPixelXYZ\""),
            ));
        }
        None => return Err(invalid(context, "insert has no repeatFor")),
    }
    let per_pixel = match o.get("channelOrder").and_then(Value::as_str) {
        Some("perPixel") => true,
        Some("perChannel") => false,
        Some(other) => {
            return Err(unsupported(
                context,
                format!("channelOrder {other:?} is not supported"),
            ));
        }
        None => return Err(invalid(context, "insert has no channelOrder")),
    };
    let templates = o
        .get("templateChannels")
        .and_then(Value::as_array)
        .ok_or_else(|| invalid(context, "insert has no templateChannels"))?;
    let templates: Vec<&str> = templates
        .iter()
        .map(|t| {
            t.as_str()
                .ok_or_else(|| invalid(context, "templateChannels entries must be strings"))
        })
        .collect::<Result<_, _>>()?;

    let mut slots = Vec::new();
    let slot_for = |pixel: &str, template: &str, slots: &mut Vec<Option<String>>| {
        let name = template.replace("$pixelKey", pixel);
        if name == template || !channels.contains_key(&name) {
            Err(invalid(
                context,
                format!(
                    "template {template:?} does not materialize to a known channel for pixel {pixel:?}"
                ),
            ))
        } else {
            slots.push(Some(name));
            Ok(())
        }
    };
    if per_pixel {
        for pixel in pixel_keys {
            for t in &templates {
                slot_for(pixel, t, &mut slots)?;
            }
        }
    } else {
        for t in &templates {
            for pixel in pixel_keys {
                slot_for(pixel, t, &mut slots)?;
            }
        }
    }
    Ok(slots)
}

/// Map an OFL channel type (top-level `type` or `capability.type`) onto a
/// [`ChannelKind`].
fn channel_kind(context: &str, ch: &Value) -> Result<(ChannelKind, Option<String>), ImportError> {
    let kind_str = ch.get("type").and_then(Value::as_str).or_else(|| {
        ch.get("capability")
            .and_then(|c| c.get("type"))
            .and_then(Value::as_str)
    });
    let kind = match kind_str {
        Some("Intensity") => ChannelKind::Intensity,
        Some("ColorIntensity") | Some("SingleColor") | Some("MultiColor") | Some("ColorTemp") => {
            ChannelKind::Color
        }
        Some("Pan") => ChannelKind::Pan,
        Some("Tilt") => ChannelKind::Tilt,
        Some("Zoom") => ChannelKind::Zoom,
        Some("Strobe") => ChannelKind::Strobe,
        Some("Gobo") => ChannelKind::Gobo,
        Some("Speed") => ChannelKind::Speed,
        Some("Effect") => ChannelKind::Effect,
        // WheelSlot, Prism, Shutter, Fog, Maintenance, NoFunction and future
        // OFL types are carried as Other.
        Some(_) => ChannelKind::Other,
        None => return Err(invalid(context, "channel has no type")),
    };
    let color = ch
        .get("color")
        .and_then(Value::as_str)
        .or_else(|| {
            ch.get("capability")
                .and_then(|c| c.get("color"))
                .and_then(Value::as_str)
        })
        .or_else(|| {
            ch.get("colors")
                .and_then(Value::as_array)
                .and_then(|a| a.first())
                .and_then(Value::as_str)
        })
        .map(str::to_owned);
    Ok((kind, color))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::fixture::{FixturePatch, Patch, UNIVERSE_CHANNELS};

    const DIMMER: &str = r#"{
        "$schema": "https://raw.githubusercontent.com/OpenLightingProject/open-fixture-library/master/schemas/fixture.json",
        "name": "Generic Dimmer",
        "shortName": "GenericDim",
        "categories": ["Dimmer"],
        "meta": { "authors": ["someone"], "createDate": "2026-01-01" },
        "availableChannels": {
            "dimmer": { "type": "Intensity", "defaultValue": 0 }
        },
        "modes": [ { "name": "1-channel", "shortName": "1-ch", "channels": ["dimmer"] } ]
    }"#;

    const MOVING: &str = r#"{
        "name": "Test Moving Head",
        "categories": ["Moving head"],
        "availableChannels": {
            "pan": { "type": "Pan", "fineChannelAliases": ["pan fine"], "defaultValue": 128 },
            "tilt": { "type": "Tilt" },
            "red": { "type": "SingleColor", "color": "red" },
            "green": { "type": "SingleColor", "color": "green" },
            "blue": { "type": "SingleColor", "color": "blue" },
            "dimmer": { "type": "Intensity" },
            "strobe": { "type": "Strobe" },
            "unused": { "type": "NoFunction" }
        },
        "modes": [
            {
                "name": "8-channel",
                "channels": ["pan", "pan fine", "tilt", null, "red", "green", "blue", "dimmer"]
            },
            {
                "name": "basic",
                "channels": [{ "insertChannel": { "name": "master", "type": "Intensity" } }]
            }
        ]
    }"#;

    /// A trimmed version of OFL's generic 4-channel dimmer pack: a matrix
    /// fixture whose template channels materialize per pixel and per group.
    const DIMMER_PACK: &str = r#"{
        "name": "4-Channel Dimmer Pack",
        "categories": ["Dimmer"],
        "matrix": {
            "pixelCount": [4, 1, 1],
            "pixelGroups": {
                "Master": "all",
                "1/2": ["1", "2"],
                "3/4": ["3", "4"]
            }
        },
        "templateChannels": {
            "Dimmer $pixelKey": { "capability": { "type": "Intensity" } }
        },
        "modes": [
            { "name": "1-channel", "channels": ["Dimmer Master"] },
            { "name": "2-channel", "channels": ["Dimmer 1/2", "Dimmer 3/4"] },
            { "name": "4-channel", "channels": ["Dimmer 1", "Dimmer 2", "Dimmer 3", "Dimmer 4"] }
        ]
    }"#;

    /// A trimmed version of a 16-pixel RGB tube: modes use matrixChannels
    /// inserts; the fixture materializes `Red 1`..`Red 16` and so on.
    const PIXEL_TUBE: &str = r#"{
        "name": "Pixel Tube 16",
        "categories": ["Pixel Bar"],
        "matrix": { "pixelCount": [16, 1, 1] },
        "templateChannels": {
            "Red $pixelKey": { "capability": { "type": "ColorIntensity", "color": "Red" } },
            "Green $pixelKey": { "capability": { "type": "ColorIntensity", "color": "Green" } },
            "Blue $pixelKey": { "capability": { "type": "ColorIntensity", "color": "Blue" } }
        },
        "modes": [
            {
                "name": "48-channel",
                "channels": [{
                    "insert": "matrixChannels",
                    "repeatFor": "eachPixelXYZ",
                    "channelOrder": "perPixel",
                    "templateChannels": ["Red $pixelKey", "Green $pixelKey", "Blue $pixelKey"]
                }]
            }
        ]
    }"#;

    #[test]
    fn parses_a_simple_fixture() {
        let f = parse(DIMMER).unwrap();
        assert_eq!(f.name, "Generic Dimmer");
        assert_eq!(f.short_name.as_deref(), Some("GenericDim"));
        assert_eq!(f.categories, vec!["Dimmer"]);
        let mode = f.mode("1-channel").unwrap();
        assert_eq!(mode.channel_count(), 1);
        assert_eq!(mode.offset("dimmer"), Some(0));
        assert_eq!(f.channels["dimmer"].kind, ChannelKind::Intensity);
    }

    #[test]
    fn parses_fine_channels_and_modes() {
        let f = parse(MOVING).unwrap();
        assert_eq!(f.modes.len(), 2);
        let mode = f.mode("8-channel").unwrap();
        assert_eq!(mode.channel_count(), 8);
        assert_eq!(mode.offset("pan"), Some(0));
        assert_eq!(mode.offset("pan fine"), Some(1));
        assert_eq!(mode.offset("red"), Some(4));
        assert_eq!(mode.offsets()[3], None, "void slot");
        assert_eq!(f.channels["pan fine"].fine_of.as_deref(), Some("pan"));
        assert_eq!(f.channels["red"].color.as_deref(), Some("red"));
        assert_eq!(f.bit_depth("pan"), 16);
        assert_eq!(f.bit_depth("tilt"), 8);

        let basic = f.mode("basic").unwrap();
        assert_eq!(basic.channel_count(), 1);
        assert_eq!(basic.offset("master"), Some(0), "insertChannel registered");
        assert_eq!(f.channels["master"].kind, ChannelKind::Intensity);
    }

    #[test]
    fn materializes_matrix_channels() {
        let f = parse(DIMMER_PACK).unwrap();
        for (mode, expected) in [("1-channel", 1), ("2-channel", 2), ("4-channel", 4)] {
            assert_eq!(f.mode(mode).unwrap().channel_count(), expected, "{mode}");
        }
        assert!(f.channels.contains_key("Dimmer Master"));
        assert!(f.channels.contains_key("Dimmer 1/2"));
        assert!(f.channels.contains_key("Dimmer 4"));
        assert_eq!(
            f.mode("1-channel").unwrap().offset("Dimmer Master"),
            Some(0)
        );
        assert_eq!(f.mode("2-channel").unwrap().offset("Dimmer 3/4"), Some(1));
        assert_eq!(
            f.mode("4-channel").unwrap().offset("Dimmer 3"),
            Some(2),
            "pixel keys are ordered X fastest"
        );
    }

    #[test]
    fn expands_matrix_inserts() {
        let f = parse(PIXEL_TUBE).unwrap();
        let mode = f.mode("48-channel").unwrap();
        assert_eq!(mode.channel_count(), 48);
        // perPixel: Red 1, Green 1, Blue 1, Red 2, ...
        assert_eq!(mode.offset("Red 1"), Some(0));
        assert_eq!(mode.offset("Green 1"), Some(1));
        assert_eq!(mode.offset("Blue 1"), Some(2));
        assert_eq!(mode.offset("Red 2"), Some(3));
        assert_eq!(mode.offset("Blue 16"), Some(47));
        assert_eq!(f.channels["Red 7"].color.as_deref(), Some("Red"));
        assert_eq!(f.channels["Red 7"].kind, ChannelKind::Color);
    }

    #[test]
    fn rejects_broken_fixtures() {
        let err = parse(r#"{"name": "X"}"#).unwrap_err().to_string();
        assert!(err.contains("no modes"), "{err}");

        let err = parse(r#"{"modes": []}"#).unwrap_err().to_string();
        assert!(err.contains("no name"), "{err}");

        let err = parse(
            r#"{"name": "X", "availableChannels": {"a": {"type": "Intensity"}},
                "modes": [{"name": "m", "channels": ["b"]}]}"#,
        )
        .unwrap_err()
        .to_string();
        assert!(err.contains("unknown channel"), "{err}");

        let err = parse(
            r#"{"name": "X", "availableChannels": {"a": {"type": "Intensity"}},
                "modes": [{"name": "m", "channels": ["a"]}, {"name": "m", "channels": ["a"]}]}"#,
        )
        .unwrap_err()
        .to_string();
        assert!(err.contains("duplicate mode"), "{err}");

        let err = parse(
            r#"{"name": "X", "matrix": {"pixelCount": [2, 1, 1], "pixelKeyLayout": "custom"},
                "templateChannels": {"A $pixelKey": {"type": "Intensity"}},
                "modes": [{"name": "m", "channels": ["A 1", "A 2"]}]}"#,
        )
        .unwrap_err()
        .to_string();
        assert!(err.contains("pixelKeyLayout"), "{err}");

        let err = parse(
            r#"{"name": "X", "matrix": {"pixelCount": [2, 1, 1]},
                "templateChannels": {"A $pixelKey": {"type": "Intensity"}},
                "modes": [{"name": "m", "channels": [{
                    "insert": "matrixChannels", "repeatFor": "eachPixelZYX",
                    "channelOrder": "perPixel", "templateChannels": ["A $pixelKey"]}]}]}"#,
        )
        .unwrap_err()
        .to_string();
        assert!(err.contains("eachPixelZYX"), "{err}");
    }

    #[test]
    fn imported_fixture_patches() {
        let defs = BTreeMap::from([
            ("mh".to_owned(), parse(MOVING).unwrap()),
            ("dim".to_owned(), parse(DIMMER).unwrap()),
            ("pack".to_owned(), parse(DIMMER_PACK).unwrap()),
        ]);
        let patch = Patch::new(
            defs,
            vec![
                FixturePatch {
                    id: "mh1".into(),
                    definition: "mh".into(),
                    mode: "8-channel".into(),
                    universe: 1,
                    address: 1,
                },
                FixturePatch {
                    id: "pack1".into(),
                    definition: "pack".into(),
                    mode: "4-channel".into(),
                    universe: 1,
                    address: 9,
                },
            ],
        )
        .unwrap();
        assert_eq!(patch.address("mh1", "blue"), Some((1, 7)));
        assert_eq!(patch.address("pack1", "Dimmer 3"), Some((1, 11)));
        assert_eq!(patch.fixtures()[0].end(), 8);
        assert_eq!(patch.fixtures()[1].end(), 12);
        assert_eq!(UNIVERSE_CHANNELS, 512);
    }
}
