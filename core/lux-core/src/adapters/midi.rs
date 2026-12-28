//! `adapter: midi` — MIDI in/out through midir.
//!
//! ```yaml
//! pads: { adapter: midi, port: "Push 2", direction: both, send_clock: false }
//! ```
//!
//! `port` matches the first port whose name contains it (case-insensitive);
//! `in_port` / `out_port` override it per direction.
//!
//! Inputs publish (channels 1–16):
//!
//! - `/midi/in/<dev>/note/<n>  velocity channel` (note-off → velocity 0)
//! - `/midi/in/<dev>/cc/<n>    value channel`
//! - `/midi/in/<dev>/pc        program channel`
//! - `/midi/in/<dev>/pitch     value channel` (-8192…8191)
//! - `/midi/in/<dev>/aftertouch value channel`
//!
//! Outputs: publish the same shapes to `/midi/out/<dev>/...` (channel
//! optional, default 1). With `send_clock: true` the master clock goes out on
//! this port; if the show's `clock.source` names this device, Lux follows its
//! MIDI clock.
//!
//! `port: "tcp://127.0.0.1:9202"` connects to the Push 2 emulator
//! (`lux-push2-sim`) in place of a MIDI port. Add `/user` for its User port.
//!
//! Ports are opened on a dedicated thread (MIDI connections aren't `Send` on
//! every platform). Incoming messages are published straight from the MIDI
//! callback, which is the lowest-latency path; the bus never blocks.

use std::sync::{Arc, Mutex};

use super::{Adapter, BoxFuture};
use crate::bus::{Bus, Event, Subscription};
use crate::clock::{
    Clock, MIDI_CLOCK, MIDI_CONTINUE, MIDI_SPP, MIDI_START, MIDI_STOP, MidiClockIn,
};
use crate::show::DeviceConfig;
use crate::value::Value;

/// Translate a raw channel message into a bus event (`None` for anything else).
pub fn bytes_to_event(device: &str, msg: &[u8]) -> Option<Event> {
    let (&status, data) = msg.split_first()?;
    if !(0x80..0xF0).contains(&status) {
        return None;
    }
    let ch = i64::from(status & 0x0F) + 1;
    let d0 = i64::from(*data.first()?);
    let base = format!("/midi/in/{device}");
    let (addr, val) = match status & 0xF0 {
        0x90 => (format!("{base}/note/{d0}"), i64::from(*data.get(1)?)),
        0x80 => (format!("{base}/note/{d0}"), 0),
        0xB0 => (format!("{base}/cc/{d0}"), i64::from(*data.get(1)?)),
        0xC0 => (format!("{base}/pc"), d0),
        0xD0 => (format!("{base}/aftertouch"), d0),
        0xE0 => (
            format!("{base}/pitch"),
            (d0 | (i64::from(*data.get(1)?) << 7)) - 8192,
        ),
        _ => return None,
    };
    Some(Event::new(addr, vec![Value::Int(val), Value::Int(ch)]).with_source(device))
}

/// Translate a `/midi/out/<dev>/...` event into raw MIDI bytes.
pub fn event_to_bytes(device: &str, ev: &Event) -> Result<Vec<u8>, String> {
    let prefix = format!("/midi/out/{device}/");
    let rest = ev
        .address
        .strip_prefix(&prefix)
        .ok_or_else(|| format!("{} is not under {prefix}", ev.address))?;
    let parts: Vec<&str> = rest.split('/').collect();
    let arg = |i: usize, default: i64| ev.args.get(i).and_then(Value::as_i64).unwrap_or(default);
    let ch = ((arg(1, 1) - 1).rem_euclid(16)) as u8;
    let d7 = |v: i64| v.clamp(0, 127) as u8;
    let num = |s: &str| {
        s.parse::<i64>()
            .map(d7)
            .map_err(|_| format!("bad number {s:?}"))
    };
    Ok(match parts.as_slice() {
        ["note", n] => {
            let v = d7(arg(0, 127));
            if v > 0 {
                vec![0x90 | ch, num(n)?, v]
            } else {
                vec![0x80 | ch, num(n)?, 0]
            }
        }
        ["cc", n] => vec![0xB0 | ch, num(n)?, d7(arg(0, 127))],
        ["pc"] => vec![0xC0 | ch, d7(arg(0, 0))],
        ["pitch"] => {
            let v = (arg(0, 0).clamp(-8192, 8191) + 8192) as u16;
            vec![0xE0 | ch, (v & 0x7F) as u8, (v >> 7) as u8]
        }
        _ => return Err(format!("unsupported MIDI out address {}", ev.address)),
    })
}

/// Index of the first name containing `wanted` (case-insensitive).
pub fn find_port(names: &[String], wanted: &str) -> Result<usize, String> {
    let w = wanted.to_lowercase();
    names
        .iter()
        .position(|n| n.to_lowercase().contains(&w))
        .ok_or_else(|| format!("no MIDI port matching {wanted:?}; available: {names:?}"))
}

pub struct MidiAdapter {
    name: String,
    cfg: DeviceConfig,
    bus: Bus,
    outgoing: Subscription,
    clock_in: Arc<Mutex<Option<MidiClockIn>>>,
}

impl MidiAdapter {
    pub fn new(name: &str, cfg: &DeviceConfig, bus: Bus) -> anyhow::Result<Self> {
        Ok(Self {
            name: name.to_owned(),
            cfg: cfg.clone(),
            outgoing: bus.subscribe(
                &format!("/midi/out/{name}/..."),
                1024,
                format!("midi-out:{name}"),
            )?,
            bus,
            clock_in: Arc::default(),
        })
    }

    /// Handle one incoming message: clock bytes drive the clock, the rest is published.
    pub fn dispatch(&self, msg: &[u8]) {
        handle_input(&self.name, &self.bus, &self.clock_in, msg);
    }
}

fn handle_input(device: &str, bus: &Bus, clock_in: &Mutex<Option<MidiClockIn>>, msg: &[u8]) {
    match msg.first() {
        Some(&s @ (MIDI_CLOCK | MIDI_START | MIDI_CONTINUE | MIDI_STOP | MIDI_SPP)) => {
            if let Some(f) = clock_in.lock().expect("clock_in poisoned").as_mut() {
                f.feed(s, &msg[1..]);
            }
        }
        _ => {
            if let Some(ev) = bytes_to_event(device, msg) {
                bus.publish(ev);
            }
        }
    }
}

impl Adapter for MidiAdapter {
    fn name(&self) -> &str {
        &self.name
    }

    fn follow_clock(&self, clock: Clock) {
        *self.clock_in.lock().expect("clock_in poisoned") = Some(MidiClockIn::new(clock));
    }

    fn run(self: Arc<Self>) -> BoxFuture {
        Box::pin(async move {
            match self.cfg.str("port").and_then(link_address) {
                Some((address, kind)) => self.run_link(address, kind).await,
                None => self.run_ports().await,
            }
        })
    }
}

/// `tcp://host:port`, or `tcp://host:port/user`: where to connect, and which of
/// the emulated Push's MIDI ports to use, as its packets number them.
fn link_address(port: &str) -> Option<(String, u8)> {
    let rest = port.strip_prefix("tcp://")?;
    Some(match rest.strip_suffix("/user") {
        Some(address) => (address.to_owned(), 2),
        None => (rest.trim_end_matches('/').to_owned(), 1),
    })
}

/// Longest packet to accept. MIDI needs far less.
const LONGEST: u32 = 1 << 20;

impl MidiAdapter {
    fn wants(&self, way: &str) -> bool {
        matches!(self.cfg.str("direction").unwrap_or("both"), d if d == way || d == "both")
    }

    /// Clock messages to send, when the show asks for them.
    fn clock_out(&self) -> anyhow::Result<Option<Subscription>> {
        if !self.wants("out") || !self.cfg.bool("send_clock").unwrap_or(false) {
            return Ok(None);
        }
        let name = format!("midi-clock:{}", self.name);
        Ok(Some(self.bus.subscribe(
            crate::clock::MidiClockOut::PATTERN,
            1024,
            name,
        )?))
    }

    /// The next message to send.
    async fn next_out(&self, clock: Option<&Subscription>) -> Vec<u8> {
        loop {
            let bytes = match clock {
                Some(cs) => tokio::select! {
                    ev = self.outgoing.recv() => event_to_bytes(&self.name, &ev),
                    ev = cs.recv() => crate::clock::MidiClockOut::byte_for(&ev).map(|b| vec![b]).ok_or_else(String::new),
                },
                None => event_to_bytes(&self.name, &self.outgoing.recv().await),
            };
            match bytes {
                Ok(b) => return b,
                Err(e) if !e.is_empty() => {
                    tracing::warn!(device = %self.name, error = %e, "bad MIDI out event")
                }
                Err(_) => {}
            }
        }
    }

    async fn run_link(&self, address: String, port: u8) -> anyhow::Result<()> {
        use tokio::io::{AsyncReadExt, AsyncWriteExt};

        let stream = tokio::net::TcpStream::connect(&address)
            .await
            .map_err(|e| anyhow::anyhow!("no Push 2 emulator at {address}: {e}"))?;
        stream.set_nodelay(true)?;
        tracing::info!(device = %self.name, %address, "connected to the Push 2 emulator");
        let (mut read, mut write) = stream.into_split();
        self.outgoing.discard_older_than(super::LATE);
        let clock = self.clock_out()?;
        let send = async {
            loop {
                let msg = self.next_out(clock.as_ref()).await;
                if self.wants("out") {
                    let mut packet = vec![port];
                    packet.extend((msg.len() as u32).to_be_bytes());
                    packet.extend(msg);
                    write.write_all(&packet).await?;
                }
            }
        };
        let receive = async {
            loop {
                let kind = read.read_u8().await?;
                let size = read.read_u32().await?;
                anyhow::ensure!(size <= LONGEST, "a packet of {size} bytes is too long");
                let mut msg = vec![0; size as usize];
                read.read_exact(&mut msg).await?;
                if kind == port && self.wants("in") {
                    self.dispatch(&msg);
                }
            }
        };
        tokio::select! {
            done = send => done,
            done = receive => done,
        }
    }
}

#[cfg(feature = "midi")]
impl MidiAdapter {
    async fn run_ports(self: Arc<Self>) -> anyhow::Result<()> {
        use std::sync::mpsc;

        let (want_in, want_out) = (self.wants("in"), self.wants("out"));
        let wanted = self.cfg.str("port").unwrap_or(&self.name).to_owned();
        let in_name = self.cfg.str("in_port").unwrap_or(&wanted).to_owned();
        let out_name = self.cfg.str("out_port").unwrap_or(&wanted).to_owned();

        let (out_tx, out_rx) = mpsc::channel::<Vec<u8>>();
        let (ready_tx, ready_rx) = tokio::sync::oneshot::channel::<anyhow::Result<()>>();
        let me = self.clone();
        // Port thread: owns the connections until the out channel closes.
        std::thread::Builder::new()
            .name(format!("midi:{}", self.name))
            .spawn(move || {
                let opened = (|| -> anyhow::Result<_> {
                    let mut input_conn = None;
                    if want_in {
                        let mut input = midir::MidiInput::new("lux")?;
                        input.ignore(midir::Ignore::SysexAndActiveSense);
                        let ports = input.ports();
                        let names: Vec<String> =
                            ports.iter().map(|p| input.port_name(p).unwrap_or_default()).collect();
                        let i = find_port(&names, &in_name).map_err(anyhow::Error::msg)?;
                        let (device, bus, clock_in) = (me.name.clone(), me.bus.clone(), me.clock_in.clone());
                        let conn = input
                            .connect(&ports[i], "lux-in", move |_, msg, _| handle_input(&device, &bus, &clock_in, msg), ())
                            .map_err(|e| anyhow::anyhow!("open MIDI in {}: {e}", names[i]))?;
                        tracing::info!(device = %me.name, port = %names[i], "MIDI in open");
                        input_conn = Some(conn);
                    }
                    let mut output_conn = None;
                    if want_out {
                        let output = midir::MidiOutput::new("lux")?;
                        let ports = output.ports();
                        let names: Vec<String> =
                            ports.iter().map(|p| output.port_name(p).unwrap_or_default()).collect();
                        let i = find_port(&names, &out_name).map_err(anyhow::Error::msg)?;
                        let conn = output
                            .connect(&ports[i], "lux-out")
                            .map_err(|e| anyhow::anyhow!("open MIDI out {}: {e}", names[i]))?;
                        tracing::info!(device = %me.name, port = %names[i], "MIDI out open");
                        output_conn = Some(conn);
                    }
                    Ok((input_conn, output_conn))
                })();
                match opened {
                    Ok((input_conn, mut output_conn)) => {
                        let _ = ready_tx.send(Ok(()));
                        while let Ok(bytes) = out_rx.recv() {
                            if let Some(out) = output_conn.as_mut() {
                                if let Err(e) = out.send(&bytes) {
                                    tracing::warn!(device = %me.name, error = %e, "MIDI send failed");
                                }
                            }
                        }
                        drop(input_conn);
                    }
                    Err(e) => {
                        let _ = ready_tx.send(Err(e));
                    }
                }
            })?;
        ready_rx
            .await
            .map_err(|_| anyhow::anyhow!("MIDI thread exited"))??;

        self.outgoing.discard_older_than(super::LATE);
        let clock = self.clock_out()?;
        loop {
            let bytes = self.next_out(clock.as_ref()).await;
            if out_tx.send(bytes).is_err() {
                anyhow::bail!("MIDI thread stopped");
            }
        }
    }
}

#[cfg(not(feature = "midi"))]
impl MidiAdapter {
    async fn run_ports(self: Arc<Self>) -> anyhow::Result<()> {
        anyhow::bail!("lux was built without the `midi` feature")
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn ev(addr: &str, args: Vec<Value>) -> Event {
        Event::new(addr, args)
    }

    #[test]
    fn input_translation() {
        let e = bytes_to_event("pads", &[0x90, 36, 100]).unwrap();
        assert_eq!(
            (e.address.as_str(), e.args.clone()),
            (
                "/midi/in/pads/note/36",
                vec![Value::Int(100), Value::Int(1)]
            )
        );
        let e = bytes_to_event("pads", &[0x89, 36, 64]).unwrap();
        assert_eq!(e.args, vec![Value::Int(0), Value::Int(10)]);
        assert_eq!(
            bytes_to_event("pads", &[0xB0, 7, 64]).unwrap().address,
            "/midi/in/pads/cc/7"
        );
        assert_eq!(
            bytes_to_event("pads", &[0xC1, 5]).unwrap().args,
            vec![Value::Int(5), Value::Int(2)]
        );
        assert_eq!(
            bytes_to_event("pads", &[0xE0, 0, 0x40]).unwrap().args[0],
            Value::Int(0)
        );
        assert!(bytes_to_event("pads", &[0xF8]).is_none());
        assert!(bytes_to_event("pads", &[0x90, 36]).is_none()); // truncated
    }

    #[test]
    fn output_translation() {
        assert_eq!(
            event_to_bytes("s", &ev("/midi/out/s/note/60", vec![90.into(), 2.into()])).unwrap(),
            vec![0x91, 60, 90]
        );
        assert_eq!(
            event_to_bytes("s", &ev("/midi/out/s/note/60", vec![0.into()])).unwrap(),
            vec![0x80, 60, 0]
        );
        assert_eq!(
            event_to_bytes("s", &ev("/midi/out/s/cc/1", vec![300.into()])).unwrap(),
            vec![0xB0, 1, 127]
        );
        assert_eq!(
            event_to_bytes("s", &ev("/midi/out/s/pc", vec![12.into(), 16.into()])).unwrap(),
            vec![0xCF, 12]
        );
        assert_eq!(
            event_to_bytes("s", &ev("/midi/out/s/pitch", vec![0.into()])).unwrap(),
            vec![0xE0, 0, 0x40]
        );
        assert!(event_to_bytes("s", &ev("/midi/out/s/bogus", vec![])).is_err());
    }

    #[test]
    fn port_matching() {
        let names: Vec<String> = [
            "Ableton Push 2 Live Port",
            "Ableton Push 2 User Port",
            "IAC Bus 1",
        ]
        .map(String::from)
        .to_vec();
        assert_eq!(find_port(&names, "push 2"), Ok(0));
        assert!(
            find_port(&names, "Launchpad")
                .unwrap_err()
                .contains("available")
        );
    }

    #[test]
    fn emulator_addresses() {
        assert_eq!(link_address("Push 2"), None);
        assert_eq!(
            link_address("tcp://127.0.0.1:9202"),
            Some(("127.0.0.1:9202".into(), 1))
        );
        assert_eq!(
            link_address("tcp://localhost:9202/user"),
            Some(("localhost:9202".into(), 2))
        );
    }

    #[tokio::test]
    async fn dispatch_publishes_and_follows_clock() {
        let bus = Bus::new();
        let notes = bus.subscribe("/midi/in/pads/...", 64, "").unwrap();
        let clock = Clock::new(bus.clone(), 120.0, 4);
        let cfg: DeviceConfig = serde_json::from_str(r#"{"adapter":"midi"}"#).unwrap();
        let a = MidiAdapter::new("pads", &cfg, bus).unwrap();
        a.follow_clock(clock.clone());
        a.dispatch(&[MIDI_START]);
        for _ in 0..24 {
            a.dispatch(&[MIDI_CLOCK]);
        }
        a.dispatch(&[0x90, 36, 1]);
        assert_eq!(clock.ticks(), 24);
        assert!(clock.is_running());
        let evs = notes.drain();
        assert_eq!(evs.len(), 1, "realtime bytes are not published as notes");
        assert_eq!(evs[0].address, "/midi/in/pads/note/36");
    }
}
