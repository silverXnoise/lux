//! `adapter: sacn` and `adapter: artnet` — DMX straight onto the network.
//!
//! ```yaml
//! stage: { adapter: sacn, universe: "1-10" }                    # multicast
//! beam:  { adapter: sacn, universe: "1-10", send: "127.0.0.1" } # one computer
//! node:  { adapter: artnet, universe: 0, send: "192.168.1.50" }
//! ```
//!
//! Publish `/dmx/out/<dev>/<universe>/<channel> value [value ...]`, or leave
//! the universe out to mean the device's first one. Channels and values work as
//! in the `ola` adapter. Universe numbers are the ones sent on the wire: sACN
//! starts at 1, Art-Net at 0.
//!
//! Only universes that changed are sent, at most `fps` times a second. Each
//! change goes out three times, since UDP can lose packets, and every universe
//! is repeated each `keepalive` seconds. Sends never wait: a packet the network
//! can't take is dropped and the next one carries the same data. See
//! `docs/dmx.md`.

use std::collections::BTreeSet;
use std::net::{Ipv4Addr, SocketAddr, SocketAddrV4, UdpSocket};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use super::ola::{DmxFrame, Stats};
use super::{Adapter, BoxFuture};
use crate::bus::{Bus, Event, Subscription};
use crate::show::DeviceConfig;

/// How often a change is sent, and an sACN stream's ending.
const REPEATS: u8 = 3;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Protocol {
    Sacn,
    ArtNet,
}

impl Protocol {
    fn port(self) -> u16 {
        match self {
            Self::Sacn => 5568,
            Self::ArtNet => 6454,
        }
    }

    fn universes(self) -> std::ops::RangeInclusive<u16> {
        match self {
            Self::Sacn => 1..=63_999,
            Self::ArtNet => 0..=32_767,
        }
    }
}

/// Who an sACN stream comes from.
#[derive(Clone, Debug)]
pub struct Source {
    /// Tells receivers that packets belong to the same sender.
    pub cid: [u8; 16],
    pub name: String,
    pub priority: u8,
}

/// One ANSI E1.31 data packet.
pub fn sacn_packet(
    source: &Source,
    universe: u16,
    sequence: u8,
    terminated: bool,
    dmx: &[u8; 512],
) -> Vec<u8> {
    // Each layer starts with 0x7 and the length from there to the packet's end.
    let length = |from: usize| (0x7000 | (126 + 512 - from) as u16).to_be_bytes();
    let mut p = Vec::with_capacity(126 + 512);
    // Root layer
    p.extend([0x00, 0x10, 0x00, 0x00]);
    p.extend(b"ASC-E1.17\0\0\0");
    p.extend(length(16));
    p.extend(4u32.to_be_bytes());
    p.extend(source.cid);
    // Framing layer
    p.extend(length(38));
    p.extend(2u32.to_be_bytes());
    let mut name = [0u8; 64];
    let mut end = source.name.len().min(63);
    while !source.name.is_char_boundary(end) {
        end -= 1;
    }
    name[..end].copy_from_slice(&source.name.as_bytes()[..end]);
    p.extend(name);
    p.push(source.priority);
    p.extend([0, 0]); // not synchronised
    p.push(sequence);
    p.push(if terminated { 0x40 } else { 0 });
    p.extend(universe.to_be_bytes());
    // DMP layer
    p.extend(length(115));
    p.extend([0x02, 0xa1, 0, 0, 0, 1]);
    p.extend(513u16.to_be_bytes());
    p.push(0); // start code: dimmer data
    p.extend(dmx);
    p
}

/// One ArtDmx packet. `sequence` runs 1–255; 0 would turn ordering off.
pub fn artnet_packet(universe: u16, sequence: u8, dmx: &[u8; 512]) -> Vec<u8> {
    let mut p = Vec::with_capacity(18 + 512);
    p.extend(b"Art-Net\0");
    p.extend(0x5000u16.to_le_bytes());
    p.extend(14u16.to_be_bytes());
    p.extend([sequence, 0]);
    p.extend(universe.to_le_bytes());
    p.extend(512u16.to_be_bytes());
    p.extend(dmx);
    p
}

/// The multicast group that carries an sACN universe.
pub fn sacn_group(universe: u16) -> Ipv4Addr {
    let [hi, lo] = universe.to_be_bytes();
    Ipv4Addr::new(239, 255, hi, lo)
}

/// The same for one device on one computer every time, so that receivers don't
/// take a restarted show for a second controller, and different on a backup
/// computer running the same show.
fn stable_cid(device: &str) -> [u8; 16] {
    let host = std::env::var("COMPUTERNAME")
        .or_else(|_| std::fs::read_to_string("/etc/hostname"))
        .unwrap_or_else(|_| {
            use std::hash::{BuildHasher, RandomState};
            RandomState::new().hash_one(0).to_string()
        });
    let fnv = |seed: u8| {
        [seed]
            .iter()
            .chain(host.trim().as_bytes())
            .chain(b"/")
            .chain(device.as_bytes())
            .fold(0xcbf2_9ce4_8422_2325u64, |h, b| {
                (h ^ u64::from(*b)).wrapping_mul(0x0100_0000_01b3)
            })
    };
    let mut cid = [0; 16];
    cid[..8].copy_from_slice(&fnv(1).to_be_bytes());
    cid[8..].copy_from_slice(&fnv(2).to_be_bytes());
    cid[6] = cid[6] & 0x0f | 0x80; // UUID version 8, "custom"
    cid[8] = cid[8] & 0x3f | 0x80;
    cid
}

/// `3`, `"1-10"` or `"1-4, 7"`, in ascending order.
fn parse_universes(v: &serde_json::Value, protocol: Protocol) -> anyhow::Result<Vec<u16>> {
    let text = match v {
        serde_json::Value::Number(n) => n.to_string(),
        serde_json::Value::String(s) => s.clone(),
        _ => anyhow::bail!("`universe` must be a number or a range such as \"1-10\""),
    };
    let allowed = protocol.universes();
    let one = |s: &str| -> anyhow::Result<u16> {
        s.trim()
            .parse()
            .ok()
            .filter(|u| allowed.contains(u))
            .ok_or_else(|| {
                anyhow::anyhow!(
                    "bad universe {:?}: use {}–{}",
                    s.trim(),
                    allowed.start(),
                    allowed.end()
                )
            })
    };
    let mut out = BTreeSet::new();
    for part in text.split(',') {
        match part.split_once('-') {
            Some((a, b)) => {
                let (a, b) = (one(a)?, one(b)?);
                anyhow::ensure!(a <= b, "universe range {:?} runs backwards", part.trim());
                out.extend(a..=b);
            }
            None => {
                out.insert(one(part)?);
            }
        }
    }
    Ok(out.into_iter().collect())
}

/// `send:` as a list: one address or several.
fn parse_send(v: &serde_json::Value) -> anyhow::Result<Vec<String>> {
    let list = match v {
        serde_json::Value::String(s) => vec![s.clone()],
        serde_json::Value::Array(a) => a
            .iter()
            .map(|x| x.as_str().map(str::to_owned))
            .collect::<Option<_>>()
            .unwrap_or_default(),
        _ => Vec::new(),
    };
    anyhow::ensure!(
        !list.is_empty(),
        "`send` must be an address or a list of addresses"
    );
    Ok(list)
}

/// A number setting, checked against its limits.
fn number(cfg: &DeviceConfig, key: &str, default: f64, min: f64, max: f64) -> anyhow::Result<f64> {
    match cfg.settings.get(key) {
        None => Ok(default),
        Some(v) => v
            .as_f64()
            .filter(|x| (min..=max).contains(x))
            .ok_or_else(|| anyhow::anyhow!("`{key}` must be a number from {min} to {max}")),
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Target {
    Multicast,
    To(SocketAddr),
}

async fn resolve(send: &str, port: u16) -> anyhow::Result<Target> {
    if send == "multicast" {
        return Ok(Target::Multicast);
    }
    let with_port = if send.contains(':') {
        send.to_owned()
    } else {
        format!("{send}:{port}")
    };
    tokio::net::lookup_host(&with_port)
        .await
        .map_err(|e| anyhow::anyhow!("can't look up {send:?}: {e}"))?
        .find(SocketAddr::is_ipv4)
        .map(Target::To)
        .ok_or_else(|| anyhow::anyhow!("{send:?} has no IPv4 address"))
}

struct Universe {
    number: u16,
    frame: DmxFrame,
    sequence: u8,
    /// Times the current data still has to go out.
    repeats: u8,
    last_sent: Option<Instant>, // None: send right away
}

pub struct NetDmxAdapter {
    name: String,
    protocol: Protocol,
    source: Source,
    send: Vec<String>,
    interface: Option<Ipv4Addr>,
    fps: f64,
    keepalive: Duration,
    /// Taken at creation, so events sent before `run` gets going count too.
    events: Subscription,
    /// Kept across restarts, so a crash doesn't black out the stage.
    universes: tokio::sync::Mutex<Vec<Universe>>,
    pub stats: Mutex<Stats>,
}

impl NetDmxAdapter {
    pub fn new(name: &str, cfg: &DeviceConfig, bus: Bus) -> anyhow::Result<Self> {
        Self::build(name, cfg, bus).map_err(|e| anyhow::anyhow!("device {name:?}: {e}"))
    }

    fn build(name: &str, cfg: &DeviceConfig, bus: Bus) -> anyhow::Result<Self> {
        let protocol = match cfg.adapter.as_str() {
            "artnet" => Protocol::ArtNet,
            _ => Protocol::Sacn,
        };
        let sacn = protocol == Protocol::Sacn;
        for key in cfg.settings.keys() {
            let known = match key.as_str() {
                "universe" | "send" | "interface" | "fps" | "keepalive" => true,
                "priority" | "source_name" => sacn,
                _ => false,
            };
            anyhow::ensure!(known, "unknown setting `{key}`");
        }
        let numbers = match cfg.settings.get("universe") {
            Some(v) => parse_universes(v, protocol)?,
            None => vec![*protocol.universes().start()],
        };
        let send = match cfg.settings.get("send") {
            Some(v) => parse_send(v)?,
            None if sacn => vec!["multicast".to_owned()],
            None => anyhow::bail!("Art-Net needs `send:` with the address of the receiver"),
        };
        anyhow::ensure!(
            sacn || !send.iter().any(|s| s == "multicast"),
            "Art-Net has no multicast: give an address in `send:`"
        );
        let interface = match cfg.settings.get("interface") {
            None => None,
            Some(v) => Some(v.as_str().and_then(|s| s.parse().ok()).ok_or_else(|| {
                anyhow::anyhow!("`interface` must be this computer's IPv4 address on that network")
            })?),
        };
        let source_name = match cfg.settings.get("source_name") {
            None => format!("Lux {name}"),
            Some(v) => v
                .as_str()
                .ok_or_else(|| anyhow::anyhow!("`source_name` must be text"))?
                .to_owned(),
        };
        Ok(Self {
            name: name.to_owned(),
            protocol,
            source: Source {
                cid: stable_cid(name),
                name: source_name,
                priority: number(cfg, "priority", 100.0, 0.0, 200.0)? as u8,
            },
            send,
            interface,
            // DMX itself tops out at 44 frames a second.
            fps: number(cfg, "fps", 40.0, 1.0, 44.0)?,
            // sACN receivers give up on a source after 2.5 s.
            keepalive: Duration::from_secs_f64(number(cfg, "keepalive", 0.8, 0.1, 2.0)?),
            events: bus.subscribe(&format!("/dmx/out/{name}/..."), 4096, format!("dmx:{name}"))?,
            universes: tokio::sync::Mutex::new(
                numbers
                    .into_iter()
                    .map(|number| Universe {
                        number,
                        frame: DmxFrame::default(),
                        sequence: 0,
                        repeats: 0,
                        last_sent: None,
                    })
                    .collect(),
            ),
            stats: Mutex::default(),
        })
    }

    fn socket(&self) -> anyhow::Result<UdpSocket> {
        let local = self.interface.unwrap_or(Ipv4Addr::UNSPECIFIED);
        let socket = UdpSocket::bind(SocketAddrV4::new(local, 0))
            .map_err(|e| anyhow::anyhow!("can't send from {local}: {e}"))?;
        socket.set_nonblocking(true)?;
        socket.set_broadcast(true)?;
        if let Some(interface) = &self.interface {
            socket2::SockRef::from(&socket).set_multicast_if_v4(interface)?;
        }
        Ok(socket)
    }

    fn apply(&self, universes: &mut [Universe], ev: &Event) {
        if let Err(e) = apply(universes, &self.name, ev) {
            tracing::warn!(device = %self.name, error = %e, "bad DMX event");
        }
    }
}

fn apply(universes: &mut [Universe], device: &str, ev: &Event) -> Result<(), String> {
    let path = ev
        .address
        .strip_prefix("/dmx/out/")
        .and_then(|a| a.strip_prefix(device))
        .unwrap_or_default();
    let parts: Vec<&str> = path.split('/').skip(1).collect();
    let universe = match parts[..] {
        [_channel] => universes.first_mut(),
        [number, _channel] => {
            let n: u16 = number
                .parse()
                .map_err(|_| format!("bad universe in {}", ev.address))?;
            universes.iter_mut().find(|u| u.number == n)
        }
        _ => return Err(format!("expected <universe>/<channel> in {}", ev.address)),
    };
    universe
        .ok_or_else(|| format!("{} isn't one of the device's universes", ev.address))?
        .frame
        .apply(ev)
}

/// An open output. Dropping it ends the sACN streams, so receivers don't have to
/// wait for a timeout to notice that the show stopped.
struct Session<'a> {
    adapter: &'a NetDmxAdapter,
    socket: UdpSocket,
    targets: Vec<Target>,
    universes: tokio::sync::MutexGuard<'a, Vec<Universe>>,
}

impl Session<'_> {
    /// Send one universe to every target; one bad target doesn't stop the rest.
    fn send(&mut self, index: usize, terminated: bool) -> std::io::Result<()> {
        let u = &mut self.universes[index];
        let packet = match self.adapter.protocol {
            Protocol::Sacn => {
                u.sequence = u.sequence.wrapping_add(1);
                let source = &self.adapter.source;
                sacn_packet(source, u.number, u.sequence, terminated, &u.frame.data)
            }
            Protocol::ArtNet => {
                u.sequence = u.sequence % 255 + 1;
                artnet_packet(u.number, u.sequence, &u.frame.data)
            }
        };
        let mut result = Ok(());
        for target in &self.targets {
            let to = match target {
                Target::To(addr) => *addr,
                Target::Multicast => (sacn_group(u.number), Protocol::Sacn.port()).into(),
            };
            if let Err(e) = self.socket.send_to(&packet, to) {
                result = Err(std::io::Error::new(e.kind(), format!("{to}: {e}")));
            }
        }
        result
    }

    /// Send what is due. Returns packets sent and the last error.
    fn flush(&mut self) -> (u64, Option<std::io::Error>) {
        let (mut sent, mut error) = (0, None);
        for i in 0..self.universes.len() {
            let u = &mut self.universes[i];
            if std::mem::take(&mut u.frame.dirty) {
                u.repeats = REPEATS;
            }
            let due = u
                .last_sent
                .is_none_or(|t| t.elapsed() >= self.adapter.keepalive);
            if u.repeats == 0 && !due {
                continue;
            }
            u.repeats = u.repeats.saturating_sub(1);
            u.last_sent = Some(Instant::now());
            let origin = u.frame.pending_origin.take();
            match self.send(i, false) {
                Ok(()) => {
                    sent += 1;
                    if let Some(o) = origin {
                        let mut stats = self.adapter.stats.lock().expect("poisoned");
                        stats.record(&self.adapter.name, o.elapsed());
                    }
                }
                Err(e) => error = Some(e),
            }
        }
        (sent, error)
    }
}

impl Drop for Session<'_> {
    fn drop(&mut self) {
        if self.adapter.protocol == Protocol::Sacn {
            for _ in 0..REPEATS {
                for i in 0..self.universes.len() {
                    let _ = self.send(i, true);
                }
            }
        }
    }
}

impl Adapter for NetDmxAdapter {
    fn name(&self) -> &str {
        &self.name
    }

    fn run(self: Arc<Self>) -> BoxFuture {
        Box::pin(async move {
            let mut targets = Vec::new();
            for s in &self.send {
                targets.push(resolve(s, self.protocol.port()).await?);
            }
            let mut session = Session {
                adapter: &self,
                socket: self.socket()?,
                targets,
                universes: self.universes.lock().await,
            };
            tracing::info!(
                device = %self.name,
                protocol = ?self.protocol,
                universes = ?session.universes.iter().map(|u| u.number).collect::<Vec<_>>(),
                to = ?self.send,
                "DMX output started"
            );
            let mut tick = tokio::time::interval(Duration::from_secs_f64(1.0 / self.fps));
            tick.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Skip);
            let mut last_report = Instant::now();
            let mut failures: u64 = 0;
            let mut last_fail_log: Option<Instant> = None;
            loop {
                tokio::select! {
                    ev = self.events.recv() => self.apply(&mut session.universes, &ev),
                    _ = tick.tick() => {
                        // Everything that has arrived goes out in the same frame.
                        for ev in self.events.drain() {
                            self.apply(&mut session.universes, &ev);
                        }
                        let (sent, error) = session.flush();
                        if let Some(e) = error {
                            failures += 1;
                            if last_fail_log.is_none_or(|t| t.elapsed() >= Duration::from_secs(10)) {
                                tracing::warn!(device = %self.name, error = %e, failures, "DMX send failed; retrying");
                                last_fail_log = Some(Instant::now());
                            }
                        } else if sent > 0 && failures > 0 {
                            tracing::info!(device = %self.name, failures, "DMX output recovered");
                            failures = 0;
                            last_fail_log = None;
                        }
                        let mut stats = self.stats.lock().expect("poisoned");
                        stats.frames_sent += sent;
                        stats.report(&self.name, &mut last_report);
                    }
                }
            }
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn adapter(bus: &Bus, json: &str) -> anyhow::Result<Arc<NetDmxAdapter>> {
        let cfg: DeviceConfig = serde_json::from_str(json).unwrap();
        Ok(Arc::new(NetDmxAdapter::new("rig", &cfg, bus.clone())?))
    }

    fn error(json: &str) -> String {
        match adapter(&Bus::new(), json) {
            Ok(_) => panic!("accepted {json}"),
            Err(e) => e.to_string(),
        }
    }

    #[test]
    fn sacn_layout() {
        let source = Source {
            cid: [7; 16],
            name: "é".repeat(40), // 80 bytes: cut between characters
            priority: 120,
        };
        let mut dmx = [0; 512];
        dmx[0] = 255;
        dmx[511] = 9;
        let p = sacn_packet(&source, 0x0102, 5, false, &dmx);
        assert_eq!(p.len(), 638);
        assert_eq!(&p[4..16], b"ASC-E1.17\0\0\0");
        assert_eq!(p[16..18], [0x72, 0x6e]);
        assert_eq!(p[22..38], [7; 16]);
        assert_eq!(p[38..40], [0x72, 0x58]);
        assert_eq!(std::str::from_utf8(&p[44..106]).unwrap(), "é".repeat(31));
        assert_eq!(p[106..108], [0, 0]);
        assert_eq!((p[108], p[111], p[112]), (120, 5, 0));
        assert_eq!(p[113..115], [1, 2]);
        assert_eq!(p[115..117], [0x72, 0x0b]);
        assert_eq!(p[123..127], [2, 1, 0, 255]);
        assert_eq!(p[637], 9);
        assert_eq!(sacn_packet(&source, 1, 0, true, &dmx)[112], 0x40);
        assert_eq!(sacn_group(0x0102), Ipv4Addr::new(239, 255, 1, 2));
    }

    #[test]
    fn artnet_layout() {
        let mut dmx = [0; 512];
        dmx[0] = 200;
        let p = artnet_packet(0x0102, 3, &dmx);
        assert_eq!(p.len(), 530);
        assert_eq!(
            p[..19],
            [
                b'A', b'r', b't', b'-', b'N', b'e', b't', 0, 0, 0x50, 0, 14, 3, 0, 2, 1, 2, 0, 200
            ]
        );
    }

    #[test]
    fn settings_are_checked() {
        let parse = |s: &str| parse_universes(&s.into(), Protocol::Sacn).unwrap();
        assert_eq!(parse("1-3, 7,2"), [1, 2, 3, 7]);
        assert!(error(r#"{"adapter":"sacn","universe":0}"#).contains("use 1–63999"));
        assert!(error(r#"{"adapter":"sacn","universe":"5-2"}"#).contains("backwards"));
        assert!(error(r#"{"adapter":"sacn","univers":1}"#).contains("`univers`"));
        assert!(error(r#"{"adapter":"sacn","fps":100}"#).contains("`fps`"));
        assert!(error(r#"{"adapter":"sacn","send":[]}"#).contains("`send`"));
        assert!(error(r#"{"adapter":"artnet"}"#).contains("needs `send:`"));
        assert!(error(r#"{"adapter":"artnet","send":"multicast"}"#).contains("no multicast"));
        assert!(error(r#"{"adapter":"artnet","send":"x","priority":1}"#).contains("`priority`"));
        assert!(
            adapter(
                &Bus::new(),
                r#"{"adapter":"artnet","universe":0,"send":"x"}"#
            )
            .is_ok()
        );
    }

    #[test]
    fn addresses_pick_the_universe() {
        let a = adapter(&Bus::new(), r#"{"adapter":"sacn","universe":"3-4"}"#).unwrap();
        let mut us = a.universes.try_lock().unwrap();
        let mut set = |addr: &str| apply(&mut us, "rig", &Event::new(addr, vec![9.into()]));
        set("/dmx/out/rig/1").unwrap();
        set("/dmx/out/rig/4/2").unwrap();
        assert!(set("/dmx/out/rig/5/1").is_err());
        assert!(set("/dmx/out/rig/4/513").is_err());
        assert!(set("/dmx/out/rig/4/1/1").is_err());
        assert_eq!((us[0].frame.data[0], us[1].frame.data[1]), (9, 9));
    }

    #[test]
    fn cid_is_stable_per_device() {
        assert_ne!(stable_cid("a"), stable_cid("b"));
        if std::env::var("COMPUTERNAME").is_ok() || std::path::Path::new("/etc/hostname").exists() {
            assert_eq!(stable_cid("a"), stable_cid("a"));
        }
    }

    /// Packets that arrive until `quiet` passes without one.
    async fn receive(socket: &tokio::net::UdpSocket, quiet: Duration) -> Vec<Vec<u8>> {
        let mut out = Vec::new();
        let mut buf = [0; 1500];
        while let Ok(r) = tokio::time::timeout(quiet, socket.recv(&mut buf)).await {
            out.push(buf[..r.unwrap()].to_vec());
        }
        out
    }

    #[tokio::test]
    async fn sacn_over_udp_until_stopped() {
        let rx = tokio::net::UdpSocket::bind("127.0.0.1:0").await.unwrap();
        let to = rx.local_addr().unwrap();
        let bus = Bus::new();
        let a = adapter(
            &bus,
            &format!(r#"{{"adapter":"sacn","universe":"1-2","send":"{to}","keepalive":2}}"#),
        )
        .unwrap();
        // Sent before the adapter runs, and still part of the first frame.
        bus.emit("/dmx/out/rig/2/10", vec![50.into(), 60.into()]);
        let task = tokio::spawn(a.clone().run());
        let quiet = Duration::from_millis(300);
        let first = receive(&rx, quiet).await;
        let of = |n: u8| {
            first
                .iter()
                .filter(move |p| p[114] == n)
                .collect::<Vec<_>>()
        };
        assert_eq!((of(1).len(), of(2).len()), (1, 3));
        assert_eq!(of(2)[0][135..137], [50, 60]);
        assert_eq!(of(2).iter().map(|p| p[111]).collect::<Vec<_>>(), [1, 2, 3]);

        task.abort();
        let last = receive(&rx, quiet).await;
        assert_eq!(last.len(), 6, "each stream is ended three times");
        assert!(last.iter().all(|p| p[112] == 0x40));

        // A restart carries on with the same picture.
        let task = tokio::spawn(a.clone().run());
        bus.emit("/dmx/out/rig/1", vec![1.into()]);
        bus.emit("/dmx/out/rig/2/1", vec![1.into()]);
        let again = receive(&rx, quiet).await;
        task.abort();
        assert!(again.iter().any(|p| p[114] == 2 && p[135] == 50));
        assert_eq!(a.stats.lock().unwrap().latencies.len(), 3);
    }

    #[tokio::test]
    async fn artnet_to_two_receivers_with_keepalive() {
        let rx = [
            tokio::net::UdpSocket::bind("127.0.0.1:0").await.unwrap(),
            tokio::net::UdpSocket::bind("127.0.0.1:0").await.unwrap(),
        ];
        let to: Vec<String> = rx
            .iter()
            .map(|r| r.local_addr().unwrap().to_string())
            .collect();
        let bus = Bus::new();
        let a = adapter(
            &bus,
            &serde_json::json!({"adapter": "artnet", "send": to, "keepalive": 0.1}).to_string(),
        )
        .unwrap();
        let task = tokio::spawn(a.run());
        bus.emit("/dmx/out/rig/0/1", vec![77.into()]);
        tokio::time::sleep(Duration::from_millis(600)).await;
        task.abort();
        for r in &rx {
            let got = receive(r, Duration::from_millis(50)).await;
            assert!(got.len() >= 5, "repeats, then keep-alives: {}", got.len());
            assert_eq!(got.last().unwrap()[18], 77);
            assert!(got.iter().all(|p| p[12] != 0));
        }
    }
}
