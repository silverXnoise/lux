use std::path::PathBuf;
use std::process::Command;

fn example() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../examples/bench-log.lux.yaml")
}

fn lux() -> Command {
    Command::new(env!("CARGO_BIN_EXE_lux"))
}

#[test]
fn validate_example() {
    let out = lux().arg("validate").arg(example()).output().unwrap();
    assert!(out.status.success());
    assert!(String::from_utf8_lossy(&out.stdout).starts_with("ok: Bench test"));
}

#[test]
fn run_example_logs_json_with_latency() {
    let out = lux()
        .args(["--log-format", "json", "run"])
        .arg(example())
        .args(["--duration", "0.3"])
        .output()
        .unwrap();
    assert!(out.status.success());
    let err = String::from_utf8_lossy(&out.stderr);
    assert!(err.contains("\"message\":\"show starting\""), "{err}");
    assert!(err.contains("\"latency_ms\""), "{err}");
}

#[test]
fn bad_show_exits_2() {
    let dir = std::env::temp_dir().join(format!("lux-cli-test-{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    let p = dir.join("bad.lux.yaml");
    std::fs::write(&p, "lux_show: 1\n").unwrap();
    let out = lux().arg("validate").arg(&p).output().unwrap();
    assert_eq!(out.status.code(), Some(2));
    assert!(String::from_utf8_lossy(&out.stderr).contains("missing field `name`"));
}

#[test]
fn schema_prints_json() {
    let out = lux().arg("schema").output().unwrap();
    let v: serde_json::Value = serde_json::from_slice(&out.stdout).unwrap();
    assert!(v.to_string().contains("lux_show"));
}

#[test]
fn fixture_imports_ofl_definition() {
    let dir = std::env::temp_dir().join(format!("lux-cli-test-{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    let p = dir.join("generic-dimmer.ofl.json");
    std::fs::write(
        &p,
        r#"{
        "name": "Generic Dimmer",
        "categories": ["Dimmer"],
        "availableChannels": {
            "dimmer": { "type": "Intensity" }
        },
        "modes": [ { "name": "1-channel", "channels": ["dimmer"] } ]
    }"#,
    )
    .unwrap();
    let out = lux().arg("fixture").arg(&p).output().unwrap();
    assert!(out.status.success());
    let stdout = String::from_utf8_lossy(&out.stdout);
    assert!(stdout.contains("ok: Generic Dimmer"), "{stdout}");
    assert!(stdout.contains("1-channel: 1 channels: dimmer"), "{stdout}");

    std::fs::write(&p, r#"{"name": "Broken"}"#).unwrap();
    let out = lux().arg("fixture").arg(&p).output().unwrap();
    assert_eq!(out.status.code(), Some(2));
    assert!(String::from_utf8_lossy(&out.stderr).contains("no modes"));
}
