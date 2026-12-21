//! Show files (ADR 0003): YAML 1.2 parsed into typed structs.
//!
//! Unknown keys and wrong types fail at load with the path to the problem.
//! `lux schema` prints a JSON Schema generated from these same structs.

use std::collections::BTreeMap;
use std::path::{Path, PathBuf};

use schemars::JsonSchema;
use serde::{Deserialize, Serialize};

use crate::bus::compile_pattern;
use crate::expr::Expr;

pub const SHOW_VERSION: u32 = 1;

#[derive(Debug, thiserror::Error)]
pub enum ShowError {
    #[error("{path}: {source}")]
    Io {
        path: String,
        source: std::io::Error,
    },
    #[error("invalid show{at}: {msg}")]
    Invalid { at: String, msg: String },
}

fn invalid(path: Option<&Path>, msg: impl Into<String>) -> ShowError {
    ShowError::Invalid {
        at: path
            .map(|p| format!(" in {}", p.display()))
            .unwrap_or_default(),
        msg: msg.into(),
    }
}

/// A scalar in a show file: a number or an expression string.
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema, PartialEq)]
#[serde(untagged)]
pub enum Scalar {
    Int(i64),
    Float(f64),
    Expr(String),
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
#[serde(deny_unknown_fields)]
pub struct ClockConfig {
    #[serde(default = "default_bpm")]
    pub bpm: f64,
    #[serde(default = "default_bpb")]
    pub beats_per_bar: u32,
    /// `internal`, or the name of a MIDI device whose clock to follow.
    #[serde(default = "default_source")]
    pub source: String,
    #[serde(default = "default_true")]
    pub autostart: bool,
}

fn default_bpm() -> f64 {
    120.0
}
fn default_bpb() -> u32 {
    4
}
fn default_source() -> String {
    "internal".into()
}
fn default_true() -> bool {
    true
}

impl Default for ClockConfig {
    fn default() -> Self {
        Self {
            bpm: default_bpm(),
            beats_per_bar: default_bpb(),
            source: default_source(),
            autostart: true,
        }
    }
}

/// A device: which adapter drives it, plus adapter-specific settings.
#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
pub struct DeviceConfig {
    pub adapter: String,
    #[serde(flatten)]
    pub settings: BTreeMap<String, serde_json::Value>,
}

impl DeviceConfig {
    pub fn str(&self, key: &str) -> Option<&str> {
        self.settings.get(key).and_then(|v| v.as_str())
    }
    pub fn f64(&self, key: &str) -> Option<f64> {
        self.settings.get(key).and_then(|v| v.as_f64())
    }
    pub fn bool(&self, key: &str) -> Option<bool> {
        self.settings.get(key).and_then(|v| v.as_bool())
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
#[serde(deny_unknown_fields, untagged)]
pub enum ActionConfig {
    /// Publish one value to an address (e.g. a DMX channel).
    Set { set: String, value: Scalar },
    /// Publish an event with any number of arguments.
    Emit {
        emit: String,
        #[serde(default)]
        args: Vec<Scalar>,
    },
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
#[serde(untagged)]
pub enum OneOrMany<T> {
    One(T),
    Many(Vec<T>),
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
#[serde(deny_unknown_fields)]
pub struct MappingConfig {
    /// Address pattern to react to.
    pub on: String,
    /// Optional condition expression.
    #[serde(default)]
    pub when: Option<String>,
    #[serde(rename = "do")]
    pub actions: OneOrMany<ActionConfig>,
}

#[derive(Debug, Clone, Serialize, Deserialize, JsonSchema)]
#[serde(deny_unknown_fields)]
pub struct ShowFile {
    pub lux_show: u32,
    pub name: String,
    #[serde(default)]
    pub clock: ClockConfig,
    #[serde(default)]
    pub devices: BTreeMap<String, DeviceConfig>,
    #[serde(default)]
    pub mappings: Vec<MappingConfig>,
}

/// A value an action computes: a constant or a compiled expression.
#[derive(Debug, Clone)]
pub enum Arg {
    Const(crate::Value),
    Expr(Expr),
}

#[derive(Debug, Clone)]
pub struct Action {
    pub address: String,
    pub args: Vec<Arg>,
}

#[derive(Debug, Clone)]
pub struct Mapping {
    pub on: String,
    pub when: Option<Expr>,
    pub actions: Vec<Action>,
}

/// A validated show, ready to run.
#[derive(Debug, Clone)]
pub struct Show {
    pub name: String,
    pub clock: ClockConfig,
    pub devices: BTreeMap<String, DeviceConfig>,
    pub mappings: Vec<Mapping>,
    pub path: Option<PathBuf>,
}

fn compile_arg(s: &Scalar) -> Result<Arg, crate::expr::ExprError> {
    Ok(match s {
        Scalar::Int(i) => Arg::Const(crate::Value::Int(*i)),
        Scalar::Float(f) => Arg::Const(crate::Value::Float(*f)),
        Scalar::Expr(src) => Arg::Expr(Expr::compile(src)?),
    })
}

fn valid_device_name(n: &str) -> bool {
    let mut chars = n.chars();
    chars
        .next()
        .is_some_and(|c| c.is_ascii_lowercase() || c.is_ascii_digit())
        && chars.all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '_' || c == '-')
}

impl Show {
    pub fn from_file(file: ShowFile, path: Option<&Path>) -> Result<Self, ShowError> {
        if file.lux_show != SHOW_VERSION {
            return Err(invalid(
                path,
                format!("lux_show must be {SHOW_VERSION}, got {}", file.lux_show),
            ));
        }
        if file.name.trim().is_empty() {
            return Err(invalid(path, "name must not be empty"));
        }
        if file.clock.bpm.is_nan() || file.clock.bpm <= 0.0 || file.clock.bpm > 999.0 {
            return Err(invalid(path, "clock.bpm must be between 0 and 999"));
        }
        if file.clock.beats_per_bar == 0 {
            return Err(invalid(path, "clock.beats_per_bar must be at least 1"));
        }
        if let Some(bad) = file.devices.keys().find(|n| !valid_device_name(n)) {
            return Err(invalid(
                path,
                format!("device name {bad:?}: use lowercase letters, digits, - and _"),
            ));
        }
        if file.clock.source != "internal" && !file.devices.contains_key(&file.clock.source) {
            return Err(invalid(
                path,
                format!("clock source {:?} is not a device", file.clock.source),
            ));
        }
        let mut mappings = Vec::new();
        for (i, m) in file.mappings.iter().enumerate() {
            let at = |e: String| invalid(path, format!("mappings[{i}]: {e}"));
            compile_pattern(&m.on).map_err(|e| at(e.to_string()))?;
            let when = m
                .when
                .as_deref()
                .map(Expr::compile)
                .transpose()
                .map_err(|e| at(e.to_string()))?;
            let raw = match &m.actions {
                OneOrMany::One(a) => std::slice::from_ref(a),
                OneOrMany::Many(v) => v.as_slice(),
            };
            if raw.is_empty() {
                return Err(at("`do` needs at least one action".into()));
            }
            let mut actions = Vec::new();
            for a in raw {
                let (address, scalars): (&str, Vec<&Scalar>) = match a {
                    ActionConfig::Set { set, value } => (set, vec![value]),
                    ActionConfig::Emit { emit, args } => (emit, args.iter().collect()),
                };
                if !address.starts_with('/') {
                    return Err(at(format!("address {address:?} must start with /")));
                }
                let args = scalars
                    .into_iter()
                    .map(compile_arg)
                    .collect::<Result<_, _>>()
                    .map_err(|e| at(e.to_string()))?;
                actions.push(Action {
                    address: address.to_owned(),
                    args,
                });
            }
            mappings.push(Mapping {
                on: m.on.clone(),
                when,
                actions,
            });
        }
        Ok(Self {
            name: file.name,
            clock: file.clock,
            devices: file.devices,
            mappings,
            path: path.map(Path::to_path_buf),
        })
    }

    pub fn parse(yaml: &str, path: Option<&Path>) -> Result<Self, ShowError> {
        let file: ShowFile =
            serde_saphyr::from_str(yaml).map_err(|e| invalid(path, e.to_string()))?;
        Self::from_file(file, path)
    }

    pub fn load(path: impl AsRef<Path>) -> Result<Self, ShowError> {
        let path = path.as_ref();
        let text = std::fs::read_to_string(path).map_err(|source| ShowError::Io {
            path: path.display().to_string(),
            source,
        })?;
        Self::parse(&text, Some(path))
    }
}

/// JSON Schema for show files, for editor autocompletion.
pub fn json_schema() -> serde_json::Value {
    serde_json::to_value(schemars::schema_for!(ShowFile)).expect("schema serializes")
}

#[cfg(test)]
mod tests {
    use super::*;

    const GOOD: &str = r#"
lux_show: 1
name: Bench
clock: { bpm: 128, autostart: false }
devices:
  pads: { adapter: midi, port: Push }
  rig: { adapter: ola, universe: 1 }
mappings:
  - on: /midi/in/pads/note/36
    do: { set: /dmx/out/rig/1, value: "velocity * 2" }
  - on: /clock/bar
    when: "value > 0"
    do:
      - { emit: /log/out/x/bar, args: [value, 3, 0.5] }
      - { set: /dmx/out/rig/2, value: 0 }
"#;

    #[test]
    fn parses_good_show() {
        let s = Show::parse(GOOD, None).unwrap();
        assert_eq!(s.clock.bpm, 128.0);
        assert!(!s.clock.autostart);
        assert_eq!(s.mappings[0].on, "/midi/in/pads/note/36"); // `on` is a string key in YAML 1.2
        assert_eq!(s.mappings[1].actions.len(), 2);
        assert_eq!(s.mappings[1].actions[0].args.len(), 3);
        assert_eq!(s.devices["rig"].f64("universe"), Some(1.0));
    }

    fn err(yaml: &str) -> String {
        Show::parse(yaml, None).unwrap_err().to_string()
    }

    #[test]
    fn rejects_bad_shows() {
        assert!(err("name: x").contains("lux_show"));
        assert!(err("lux_show: 1\nname: x\nbogus: 1").contains("bogus"));
        assert!(err("lux_show: 2\nname: x").contains("lux_show must be 1"));
        assert!(
            err("lux_show: 1\nname: x\ndevices: { Bad: { adapter: log } }").contains("device name")
        );
        assert!(err("lux_show: 1\nname: x\nclock: { source: ghost }").contains("not a device"));
        assert!(
            err("lux_show: 1\nname: x\nmappings: [{ on: /a, do: { set: /b } }]")
                .contains("mappings")
        );
        assert!(
            err(
                "lux_show: 1\nname: x\nmappings: [{ on: /a, do: { emit: /b, args: [\"os + 1\"] } }]"
            )
            .contains("unknown name")
        );
        assert!(
            err("lux_show: 1\nname: x\nmappings: [{ on: \"/a/[b\", do: { emit: /b } }]")
                .contains("pattern")
        );
    }

    #[test]
    fn schema_generates() {
        let s = json_schema();
        assert!(s.to_string().contains("lux_show"));
    }
}
