//! `adapter: laser` — RGB galvo lasers through Libera (ADR 0004).
//!
//! ```yaml
//! beam:
//!   adapter: laser
//!   controller: auto          # or a name/id from `lux lasers`
//!   max_brightness: 0.1
//!   zone: [-1, -0.2, 1, 1]    # left, bottom, right, top
//!   layers:
//!     ring: { shape: circle, size: 0.6, color: [0, 1, 0], spin: 0.1 }
//! ```
//!
//! Bus addresses, under `/laser/out/<dev>/`:
//! - `arm 1|0`, `blackout 1|0`, `brightness 0..1`
//! - `<layer>/<shape|size|x|y|position|rotate|spin|sides|color|level> value...`
//!
//! Reported under `/laser/in/<dev>/`: `armed`, `connected`, `status`.
//!
//! Frames go to `lux-laser-bridge`, a separate program that links Libera, so
//! a crash in a laser driver can't take the show down. Every start and every
//! lost controller leaves the laser disarmed until something arms it again.

use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use anyhow::Context;
use schemars::JsonSchema;
use serde::{Deserialize, Serialize};
use tokio::io::{AsyncBufReadExt, AsyncRead, AsyncWrite, AsyncWriteExt, BufReader};
use tokio::process::{Child, Command};

use super::{Adapter, BoxFuture};
use crate::bus::{Bus, Event, Subscription};
use crate::laser::{self, Layer, Limiter, Point};
use crate::show::DeviceConfig;

/// Version of the messages exchanged with the bridge program.
const PROTOCOL: u64 = 1;
const BRIDGE_NAME: &str = "lux-laser-bridge";
/// A bridge that can't take a frame for this long is treated as hung.
const WRITE_TIMEOUT: Duration = Duration::from_millis(500);

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(deny_unknown_fields, default)]
pub struct LaserConfig {
    /// Controller name or id as shown by `lux lasers`; `auto` uses the only
    /// one found and waits if there are several.
    pub controller: String,
    /// Points a second. Stay within the projector's scanner rating.
    pub rate: u32,
    /// New frames a second.
    pub fps: f64,
    /// How far ahead the controller buffers.
    pub latency_ms: u32,
    /// Colour delay against the mirrors, in tenths of a millisecond.
    pub scanner_sync: Option<f64>,
    /// Ceiling for every colour channel, 0 to 1.
    pub max_brightness: f64,
    /// Area light may reach, as left, bottom, right, top.
    pub zone: [f64; 4],
    /// Allow beams that stand still and very small pictures.
    pub allow_static_beams: bool,
    /// Look for multichannel sound cards wired to a laser too.
    pub audio: bool,
    /// Path to the bridge program, if it isn't found by itself.
    pub bridge: Option<PathBuf>,
    pub layers: BTreeMap<String, Layer>,
}

impl Default for LaserConfig {
    fn default() -> Self {
        Self {
            controller: "auto".into(),
            rate: 30_000,
            fps: 60.0,
            latency_ms: 50,
            scanner_sync: None,
            max_brightness: 0.1,
            zone: [-1.0, -1.0, 1.0, 1.0],
            allow_static_beams: false,
            audio: false,
            bridge: None,
            layers: BTreeMap::new(),
        }
    }
}

impl LaserConfig {
    pub fn from_device(cfg: &DeviceConfig) -> anyhow::Result<Self> {
        let settings = serde_json::to_value(&cfg.settings)?;
        let c: Self = serde_json::from_value(settings)?;
        anyhow::ensure!(
            (1_000..=200_000).contains(&c.rate),
            "rate must be between 1000 and 200000"
        );
        // Libera blanks after 100 ms without a frame, so stay well above 10.
        anyhow::ensure!(
            (20.0..=200.0).contains(&c.fps),
            "fps must be between 20 and 200"
        );
        anyhow::ensure!(
            (10..=1000).contains(&c.latency_ms),
            "latency_ms must be between 10 and 1000"
        );
        anyhow::ensure!(
            (0.0..=1.0).contains(&c.max_brightness),
            "max_brightness must be between 0 and 1"
        );
        let [left, bottom, right, top] = c.zone;
        anyhow::ensure!(
            -1.0 <= left
                && left < right
                && right <= 1.0
                && -1.0 <= bottom
                && bottom < top
                && top <= 1.0,
            "zone must be [left, bottom, right, top] within -1 to 1"
        );
        for (name, layer) in &c.layers {
            layer
                .validate()
                .map_err(|e| anyhow::anyhow!("layer {name:?}: {e}"))?;
        }
        Ok(c)
    }
}

/// Find the bridge: the configured path, `LUX_LASER_BRIDGE`, next to the
/// `lux` program, the CMake build folder in the working directory, then PATH.
pub fn find_bridge(configured: Option<&Path>) -> PathBuf {
    if let Some(p) = configured {
        return p.to_owned();
    }
    if let Some(p) = std::env::var_os("LUX_LASER_BRIDGE") {
        return p.into();
    }
    let file = format!("{BRIDGE_NAME}{}", std::env::consts::EXE_SUFFIX);
    let beside = std::env::current_exe()
        .ok()
        .and_then(|p| p.parent().map(|d| d.join(&file)));
    let built = Path::new("target").join("laser-bridge");
    beside
        .into_iter()
        // Visual Studio builds add a folder for the configuration.
        .chain([built.join(&file), built.join("Release").join(&file)])
        .find(|p| p.is_file())
        .unwrap_or_else(|| file.into())
}

fn bridge_command(path: &Path) -> Command {
    // An explicit path keeps `target/...` working on every platform.
    let program = path.canonicalize().unwrap_or_else(|_| path.to_owned());
    Command::new(program)
}

fn missing_bridge(path: &Path) -> String {
    format!(
        "can't start {} (build it with the steps in adapters/laser-bridge/README.md)",
        path.display()
    )
}

#[derive(Clone, Debug, Deserialize)]
pub struct ControllerInfo {
    pub id: String,
    pub name: String,
    #[serde(rename = "type")]
    pub kind: String,
    pub max_rate: u32,
    pub ip: Option<String>,
}

#[derive(Debug, Deserialize)]
#[serde(tag = "event", rename_all = "lowercase")]
enum BridgeEvent {
    Hello {
        protocol: u64,
    },
    Waiting {
        found: Vec<ControllerInfo>,
    },
    Controller {
        rate: u32,
        controller: ControllerInfo,
    },
    Connected {
        connected: bool,
    },
    Armed {
        armed: bool,
        reason: String,
    },
    Status {
        status: String,
        errors: String,
    },
    List {
        found: Vec<ControllerInfo>,
    },
}

/// Libraries inside the bridge print their own lines; only JSON is for us.
fn parse_line(line: &str) -> Option<BridgeEvent> {
    match serde_json::from_str(line) {
        Ok(ev) => Some(ev),
        Err(_) => {
            tracing::trace!(line, "laser bridge output");
            None
        }
    }
}

/// Ask the bridge which laser controllers it can see.
pub async fn list_controllers(
    bridge: Option<&Path>,
    wait: Duration,
    audio: bool,
) -> anyhow::Result<Vec<ControllerInfo>> {
    let path = find_bridge(bridge);
    let mut cmd = bridge_command(&path);
    cmd.args(["--list", "--wait", &wait.as_secs_f64().to_string()]);
    if audio {
        cmd.arg("--audio");
    }
    let out = cmd
        .stdin(Stdio::null())
        .stderr(Stdio::null())
        .kill_on_drop(true)
        .output()
        .await
        .with_context(|| missing_bridge(&path))?;
    String::from_utf8_lossy(&out.stdout)
        .lines()
        .find_map(|l| match parse_line(l) {
            Some(BridgeEvent::List { found }) => Some(found),
            _ => None,
        })
        .with_context(|| format!("{BRIDGE_NAME} gave no list ({})", out.status))
}

fn message(kind: u8, payload: &[u8]) -> Vec<u8> {
    let mut m = Vec::with_capacity(8 + payload.len());
    m.extend([b'L', b'X', kind, 0]);
    m.extend((payload.len() as u32).to_le_bytes());
    m.extend(payload);
    m
}

fn frame_message(points: &[Point]) -> Vec<u8> {
    let mut payload = Vec::with_capacity(points.len() * 20);
    for p in points {
        for v in [p.x, p.y, p.r, p.g, p.b] {
            payload.extend(v.to_le_bytes());
        }
    }
    message(b'F', &payload)
}

/// Both ends of the pipe to a bridge.
pub struct Link {
    pub to: Box<dyn AsyncWrite + Send + Unpin>,
    pub from: Box<dyn AsyncRead + Send + Unpin>,
    process: Option<Process>,
}

impl Link {
    /// A link without a process behind it (tests, simulators).
    pub fn new(
        to: impl AsyncWrite + Send + Unpin + 'static,
        from: impl AsyncRead + Send + Unpin + 'static,
    ) -> Self {
        Self {
            to: Box::new(to),
            from: Box::new(from),
            process: None,
        }
    }
}

/// The bridge disarms and exits when its stdin closes. Give it time to do
/// that, and kill it only if it doesn't.
struct Process(Option<Child>);

impl Drop for Process {
    fn drop(&mut self) {
        let Some(mut child) = self.0.take() else {
            return;
        };
        std::thread::spawn(move || {
            let deadline = Instant::now() + Duration::from_secs(5);
            while Instant::now() < deadline {
                if !matches!(child.try_wait(), Ok(None)) {
                    return;
                }
                std::thread::sleep(Duration::from_millis(50));
            }
            let _ = child.start_kill();
        });
    }
}

pub type Connector = Arc<dyn Fn() -> anyhow::Result<Link> + Send + Sync>;

fn spawn_bridge(cfg: &LaserConfig) -> anyhow::Result<Link> {
    let path = find_bridge(cfg.bridge.as_deref());
    let mut cmd = bridge_command(&path);
    cmd.args(["--controller", &cfg.controller])
        .args(["--rate", &cfg.rate.to_string()])
        .args(["--latency-ms", &cfg.latency_ms.to_string()]);
    if let Some(sync) = cfg.scanner_sync {
        cmd.args(["--scanner-sync", &sync.to_string()]);
    }
    if cfg.audio {
        cmd.arg("--audio");
    }
    let mut child = cmd
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .with_context(|| missing_bridge(&path))?;
    let to = child.stdin.take().context("bridge stdin")?;
    let from = child.stdout.take().context("bridge stdout")?;
    let log = child.stderr.take().context("bridge stderr")?;
    tokio::spawn(async move {
        let mut lines = BufReader::new(log).lines();
        while let Ok(Some(line)) = lines.next_line().await {
            tracing::debug!(line, "laser bridge");
        }
    });
    Ok(Link {
        process: Some(Process(Some(child))),
        ..Link::new(to, from)
    })
}

/// What the show has asked for. Kept across bridge restarts, except arming.
#[derive(Clone)]
struct Picture {
    layers: BTreeMap<String, Layer>,
    brightness: f64,
    blackout: bool,
}

impl Picture {
    fn apply(&mut self, ev: &Event) -> Result<(), String> {
        // laser / out / device / [layer /] parameter
        let parts: Vec<&str> = ev.parts().skip(3).collect();
        match parts[..] {
            ["brightness"] => {
                self.brightness = ev
                    .arg_f64(0)
                    .filter(|v| v.is_finite())
                    .ok_or("brightness needs a number")?
                    .clamp(0.0, 1.0);
                Ok(())
            }
            [layer, param] => self
                .layers
                .get_mut(layer)
                .ok_or_else(|| format!("no layer {layer:?} in the show file"))?
                .set(param, &ev.args),
            _ => Err(format!("unknown laser address {}", ev.address)),
        }
    }
}

pub struct LaserAdapter {
    name: String,
    bus: Bus,
    cfg: LaserConfig,
    limiter: Limiter,
    connector: Mutex<Connector>,
    picture: Mutex<Picture>,
    /// Shape and brightness changes. Taken at creation, so the first ones aren't
    /// lost; `run` subscribes to arming itself, so no old request can arm.
    changes: Subscription,
    /// The rate in use, which the controller can cap below the configured one.
    rate: AtomicU32,
}

impl LaserAdapter {
    pub fn new(name: &str, cfg: &DeviceConfig, bus: Bus) -> anyhow::Result<Self> {
        let cfg =
            LaserConfig::from_device(cfg).with_context(|| format!("laser device {name:?}"))?;
        let spawn_cfg = cfg.clone();
        Ok(Self {
            name: name.to_owned(),
            changes: bus.subscribe(
                &format!("/laser/out/{name}/..."),
                4096,
                format!("laser:{name}"),
            )?,
            bus,
            limiter: Limiter {
                max_brightness: cfg.max_brightness as f32,
                zone: cfg.zone.map(|v| v as f32),
                allow_static_beams: cfg.allow_static_beams,
                rate: cfg.rate,
            },
            connector: Mutex::new(Arc::new(move || spawn_bridge(&spawn_cfg))),
            rate: AtomicU32::new(cfg.rate),
            picture: Mutex::new(Picture {
                layers: cfg.layers.clone(),
                brightness: 1.0,
                blackout: false,
            }),
            cfg,
        })
    }

    /// Swap how the bridge is reached (tests, simulators).
    pub fn set_connector(&self, connector: Connector) {
        *self.connector.lock().expect("poisoned") = connector;
    }

    fn frame(&self, seconds: f64) -> Vec<u8> {
        let rate = self.rate.load(Ordering::Relaxed);
        let picture = self.picture.lock().expect("poisoned");
        let master = if picture.blackout {
            0.0
        } else {
            picture.brightness
        };
        let mut points = laser::render(picture.layers.values(), master, seconds, rate);
        drop(picture);
        let limiter = Limiter {
            rate,
            ..self.limiter.clone()
        };
        limiter.apply(&mut points);
        frame_message(&points)
    }

    fn report(&self, what: &str, value: impl Into<crate::Value>) {
        self.bus.publish(
            Event::new(
                format!("/laser/in/{}/{what}", self.name),
                vec![value.into()],
            )
            .with_source(self.name.clone()),
        );
    }

    fn on_bridge(&self, ev: BridgeEvent) -> anyhow::Result<()> {
        let device = self.name.as_str();
        match ev {
            BridgeEvent::Hello { protocol } => anyhow::ensure!(
                protocol == PROTOCOL,
                "{BRIDGE_NAME} speaks protocol {protocol}, Lux needs {PROTOCOL}; rebuild it"
            ),
            BridgeEvent::Waiting { found } => {
                let found: Vec<&str> = found.iter().map(|c| c.name.as_str()).collect();
                tracing::warn!(device, wanted = %self.cfg.controller, ?found, "waiting for a laser controller");
            }
            BridgeEvent::Controller { rate, controller } => {
                self.rate.store(rate, Ordering::Relaxed);
                tracing::info!(device, name = %controller.name, kind = %controller.kind, rate, "laser controller selected");
            }
            BridgeEvent::Connected { connected } => {
                if connected {
                    tracing::info!(device, "laser controller connected, disarmed");
                } else {
                    tracing::error!(device, "laser controller lost");
                }
                self.report("connected", connected);
            }
            BridgeEvent::Armed { armed, reason } => {
                tracing::warn!(device, armed, reason, "laser arm state");
                self.report("armed", armed);
            }
            BridgeEvent::Status { status, errors } => {
                if status != "good" {
                    tracing::warn!(device, status, errors, "laser controller status");
                }
                self.report("status", status);
            }
            BridgeEvent::List { .. } => {}
        }
        Ok(())
    }
}

async fn write(to: &mut (dyn AsyncWrite + Send + Unpin), data: &[u8]) -> anyhow::Result<()> {
    tokio::time::timeout(WRITE_TIMEOUT, async {
        to.write_all(data).await?;
        to.flush().await
    })
    .await
    .context("laser bridge is not responding")?
    .context("laser bridge stopped")
}

impl Adapter for LaserAdapter {
    fn name(&self) -> &str {
        &self.name
    }

    fn run(self: Arc<Self>) -> BoxFuture {
        Box::pin(async move {
            // Arm and blackout get their own queue, so a flood of shape
            // changes can neither delay them nor push them out.
            let safety = self.bus.subscribe(
                &format!("/laser/out/{}/{{arm,blackout}}", self.name),
                256,
                format!("laser-safety:{}", self.name),
            )?;
            // Disarmed until told otherwise, also after a restart.
            self.report("armed", false);
            let connector = self.connector.lock().expect("poisoned").clone();
            let Link {
                mut to,
                from,
                process: _process,
            } = connector()?;
            let mut lines = BufReader::new(from).lines();
            let started = Instant::now();
            let mut tick = tokio::time::interval(Duration::from_secs_f64(1.0 / self.cfg.fps));
            tick.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Skip);
            let mut origin: Option<Instant> = None;
            loop {
                tokio::select! {
                    biased;
                    ev = safety.recv() => {
                        let Some(on) = ev.arg_f64(0).map(|v| v > 0.0) else {
                            tracing::warn!(device = %self.name, address = %ev.address, "needs 1 or 0");
                            continue;
                        };
                        if ev.last_part() == "arm" {
                            write(&mut *to, &message(b'A', &[u8::from(on)])).await?;
                        } else {
                            self.picture.lock().expect("poisoned").blackout = on;
                            write(&mut *to, &self.frame(started.elapsed().as_secs_f64())).await?;
                        }
                    }
                    line = lines.next_line() => {
                        let line = line?.context("laser bridge exited")?;
                        if let Some(ev) = parse_line(&line) {
                            self.on_bridge(ev)?;
                        }
                    }
                    _ = tick.tick() => {
                        write(&mut *to, &self.frame(started.elapsed().as_secs_f64())).await?;
                        if let Some(o) = origin.take() {
                            tracing::debug!(device = %self.name, latency_ms = o.elapsed().as_secs_f64() * 1e3, "laser frame");
                        }
                    }
                    ev = self.changes.recv() => {
                        if matches!(ev.last_part(), "arm" | "blackout") && ev.parts().count() == 4 {
                            continue; // handled above
                        }
                        let applied = self.picture.lock().expect("poisoned").apply(&ev);
                        match applied {
                            Ok(()) => {
                                let o = ev.origin_or_ts();
                                origin = Some(origin.map_or(o, |old| old.min(o)));
                            }
                            Err(e) => tracing::warn!(device = %self.name, address = %ev.address, error = %e, "bad laser event"),
                        }
                    }
                }
            }
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::Value;
    use tokio::io::{AsyncReadExt, DuplexStream};

    fn config(yaml: &str) -> DeviceConfig {
        serde_saphyr::from_str(yaml).unwrap()
    }

    const RING: &str = "{ adapter: laser, max_brightness: 0.5, layers: { ring: { size: 0.5 } } }";

    /// Lux on one side, a hand-driven bridge on the other.
    fn connected(yaml: &str, bus: &Bus) -> (Arc<LaserAdapter>, DuplexStream, DuplexStream) {
        let a = Arc::new(LaserAdapter::new("beam", &config(yaml), bus.clone()).unwrap());
        let (to, bridge_in) = tokio::io::duplex(1 << 20);
        let (bridge_out, from) = tokio::io::duplex(1 << 16);
        let link = Mutex::new(Some(Link::new(to, from)));
        a.set_connector(Arc::new(move || {
            link.lock().unwrap().take().context("only one link")
        }));
        (a, bridge_in, bridge_out)
    }

    async fn next(bridge: &mut DuplexStream) -> (u8, Vec<u8>) {
        let mut head = [0; 8];
        bridge.read_exact(&mut head).await.unwrap();
        assert_eq!(&head[..2], b"LX");
        let mut body = vec![0; u32::from_le_bytes(head[4..].try_into().unwrap()) as usize];
        bridge.read_exact(&mut body).await.unwrap();
        (head[2], body)
    }

    fn brightest(body: &[u8]) -> f32 {
        body.chunks_exact(20)
            .flat_map(|p| [8, 12, 16].map(|i| f32::from_le_bytes(p[i..i + 4].try_into().unwrap())))
            .fold(0.0, f32::max)
    }

    #[test]
    fn config_is_checked() {
        let bus = Bus::new();
        let err = |yaml: &str| {
            format!(
                "{:#}",
                LaserAdapter::new("beam", &config(yaml), bus.clone())
                    .err()
                    .expect("should fail")
            )
        };
        assert!(err("{ adapter: laser, max_brightnes: 1 }").contains("max_brightnes"));
        assert!(err("{ adapter: laser, max_brightness: 2 }").contains("max_brightness"));
        assert!(err("{ adapter: laser, zone: [0, 0, -1, 1] }").contains("zone"));
        assert!(err("{ adapter: laser, rate: 5 }").contains("rate"));
        assert!(err("{ adapter: laser, layers: { a: { shape: path } } }").contains("two points"));
        assert!(LaserAdapter::new("beam", &config(RING), bus.clone()).is_ok());
    }

    #[tokio::test]
    async fn sends_frames_and_never_arms_by_itself() {
        let bus = Bus::new();
        let (a, mut input, mut output) = connected(RING, &bus);
        let states = bus.subscribe("/laser/in/beam/...", 64, "").unwrap();
        let task = tokio::spawn(a.run());
        for _ in 0..5 {
            let (kind, body) = next(&mut input).await;
            assert_eq!(kind, b'F');
            assert_eq!(brightest(&body), 0.5, "limited to max_brightness");
        }
        bus.emit("/laser/out/beam/arm", vec![1.into()]);
        while next(&mut input).await != (b'A', vec![1]) {}
        // What the bridge says is what gets reported, not what was asked for.
        output
            .write_all(
                b"some library noise\n{\"event\":\"armed\",\"armed\":true,\"reason\":\"\"}\n",
            )
            .await
            .unwrap();
        assert_eq!(states.recv().await.args, vec![Value::Bool(false)]);
        assert_eq!(states.recv().await.args, vec![Value::Bool(true)]);
        task.abort();
    }

    #[tokio::test]
    async fn layer_changes_and_blackout_reach_the_frame() {
        let bus = Bus::new();
        let (a, mut input, _output) = connected(RING, &bus);
        let task = tokio::spawn(a.run());
        next(&mut input).await;
        bus.emit("/laser/out/beam/ring/level", vec![0.5.into()]);
        bus.emit("/laser/out/beam/nope/level", vec![0.5.into()]); // logged, ignored
        let mut level = 1.0;
        for _ in 0..10 {
            level = brightest(&next(&mut input).await.1);
        }
        assert_eq!(level, 0.25);
        bus.emit("/laser/out/beam/blackout", vec![1.into()]);
        for _ in 0..10 {
            level = brightest(&next(&mut input).await.1);
        }
        assert_eq!(level, 0.0);
        task.abort();
    }

    #[tokio::test]
    async fn disarm_survives_a_flood_of_changes() {
        let bus = Bus::new();
        let (a, mut input, _output) = connected(RING, &bus);
        let task = tokio::spawn(a.run());
        next(&mut input).await;
        bus.emit("/laser/out/beam/arm", vec![0.into()]);
        for i in 0..10_000 {
            bus.emit("/laser/out/beam/ring/rotate", vec![i.into()]);
        }
        let disarm = async { while next(&mut input).await != (b'A', vec![0]) {} };
        tokio::time::timeout(Duration::from_secs(2), disarm)
            .await
            .expect("disarm was lost");
        task.abort();
    }

    #[tokio::test]
    async fn fails_when_the_bridge_goes_away_or_is_too_old() {
        let bus = Bus::new();
        let (a, input, output) = connected(RING, &bus);
        drop((input, output));
        assert!(a.run().await.is_err());

        let (a, _input, mut output) = connected(RING, &bus);
        output
            .write_all(b"{\"event\":\"hello\",\"protocol\":99}\n")
            .await
            .unwrap();
        let e = a.run().await.unwrap_err();
        assert!(e.to_string().contains("rebuild"), "{e}");
    }

    #[tokio::test]
    async fn missing_bridge_explains_itself() {
        let bus = Bus::new();
        let cfg = config("{ adapter: laser, bridge: /no/such/bridge }");
        let a = Arc::new(LaserAdapter::new("beam", &cfg, bus).unwrap());
        let e = format!("{:#}", a.run().await.unwrap_err());
        assert!(e.contains("laser-bridge/README.md"), "{e}");
    }
}
