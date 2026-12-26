//! `adapter: ola` — DMX out through the Open Lighting Architecture daemon.
//!
//! ```yaml
//! rig: { adapter: ola, universe: 1, host: "localhost:9090", fps: 40 }
//! ```
//!
//! Publish `/dmx/out/<dev>/<channel> value [value ...]` (channels 1–512,
//! values 0–255, floats are rounded). Several values fill consecutive
//! channels. A blackout frame is sent on start; after that, frames go out at
//! `fps` when something changed, plus a keep-alive (default once a second).
//!
//! Uses olad's built-in HTTP endpoint (`POST /set_dmx`), so OLA runs as a
//! separate process and nothing from it is linked in. Sends happen on a
//! blocking worker with a short timeout so a hung olad can't stall the core;
//! changes that arrive meanwhile are coalesced into the next frame.

use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use super::{Adapter, BoxFuture};
use crate::bus::{Bus, Event, Subscription};
use crate::show::DeviceConfig;

pub type Sender = Arc<dyn Fn(u16, &[u8]) -> anyhow::Result<()> + Send + Sync>;

/// Sender that posts frames to olad's `/set_dmx`.
pub fn http_sender(host: &str, timeout: Duration) -> Sender {
    let url = format!("http://{host}/set_dmx");
    let agent: ureq::Agent = ureq::Agent::config_builder()
        .timeout_global(Some(timeout))
        .build()
        .into();
    Arc::new(move |universe, frame| {
        let data = frame
            .iter()
            .map(u8::to_string)
            .collect::<Vec<_>>()
            .join(",");
        agent
            .post(&url)
            .send_form([("u", universe.to_string()), ("d", data)])?;
        Ok(())
    })
}

pub struct DmxFrame {
    pub data: [u8; 512],
    pub dirty: bool,
    pub pending_origin: Option<Instant>,
}

impl Default for DmxFrame {
    fn default() -> Self {
        Self {
            data: [0; 512],
            dirty: false,
            pending_origin: None,
        }
    }
}

impl DmxFrame {
    pub fn apply(&mut self, ev: &Event) -> Result<(), String> {
        let start: usize = ev
            .last_part()
            .parse()
            .map_err(|_| format!("bad DMX channel in {}", ev.address))?;
        if !(1..=512).contains(&start) {
            return Err(format!("DMX channel {start} out of range 1–512"));
        }
        for (i, v) in ev.args.iter().enumerate() {
            let ch = start + i;
            if ch > 512 {
                break;
            }
            let x = v
                .as_f64()
                .ok_or_else(|| format!("non-numeric DMX value {v}"))?;
            self.data[ch - 1] = x.round().clamp(0.0, 255.0) as u8;
        }
        self.dirty = true;
        let origin = ev.origin_or_ts();
        self.pending_origin = Some(self.pending_origin.map_or(origin, |o| o.min(origin)));
        Ok(())
    }
}

#[derive(Default)]
pub struct Stats {
    pub frames_sent: u64,
    pub latencies: Vec<Duration>,
}

impl Stats {
    /// Note the time from an input to the frame that carried it.
    pub fn record(&mut self, device: &str, latency: Duration) {
        tracing::debug!(
            device,
            latency_ms = latency.as_secs_f64() * 1e3,
            "DMX frame"
        );
        self.latencies.push(latency);
    }

    /// Log a latency summary, at most every 10 s.
    pub fn report(&mut self, device: &str, last: &mut Instant) {
        if last.elapsed() < Duration::from_secs(10) || self.latencies.is_empty() {
            return;
        }
        let mut l = std::mem::take(&mut self.latencies);
        l.sort();
        tracing::info!(
            device,
            frames = self.frames_sent,
            p50_ms = l[l.len() / 2].as_secs_f64() * 1e3,
            max_ms = l[l.len() - 1].as_secs_f64() * 1e3,
            "DMX latency"
        );
        *last = Instant::now();
    }
}

pub struct OlaAdapter {
    name: String,
    /// Taken at creation, so events sent before `run` gets going count too.
    events: Subscription,
    universe: u16,
    fps: f64,
    keepalive: Duration,
    sender: Mutex<Sender>,
    pub stats: Mutex<Stats>,
}

impl OlaAdapter {
    pub fn new(name: &str, cfg: &DeviceConfig, bus: Bus) -> anyhow::Result<Self> {
        let host = cfg.str("host").unwrap_or("localhost:9090");
        Ok(Self {
            name: name.to_owned(),
            events: bus.subscribe(&format!("/dmx/out/{name}/*"), 4096, format!("dmx:{name}"))?,
            universe: cfg.f64("universe").unwrap_or(1.0) as u16,
            fps: cfg.f64("fps").unwrap_or(40.0).clamp(1.0, 1000.0),
            keepalive: Duration::from_secs_f64(cfg.f64("keepalive").unwrap_or(1.0).max(0.05)),
            sender: Mutex::new(http_sender(host, Duration::from_millis(500))),
            stats: Mutex::default(),
        })
    }

    /// Swap the frame sender (tests, simulators).
    pub fn set_sender(&self, sender: Sender) {
        *self.sender.lock().expect("poisoned") = sender;
    }
}

impl Adapter for OlaAdapter {
    fn name(&self) -> &str {
        &self.name
    }

    fn run(self: Arc<Self>) -> BoxFuture {
        Box::pin(async move {
            let mut frame = DmxFrame::default();
            let mut tick = tokio::time::interval(Duration::from_secs_f64(1.0 / self.fps));
            tick.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Skip);
            let mut last_sent: Option<Instant> = None; // None → send blackout right away
            let mut last_report = Instant::now();
            // While olad is unreachable, retry once per keep-alive and log only
            // the first failure, then a reminder every 10 s.
            let mut retry_at: Option<Instant> = None;
            let mut failures: u64 = 0;
            let mut last_fail_log: Option<Instant> = None;
            loop {
                tokio::select! {
                    ev = self.events.recv() => {
                        if let Err(e) = frame.apply(&ev) {
                            tracing::warn!(device = %self.name, error = %e, "bad DMX event");
                        }
                    }
                    _ = tick.tick() => {
                        let due = last_sent.is_none_or(|t| t.elapsed() >= self.keepalive);
                        if (!frame.dirty && !due) || retry_at.is_some_and(|t| Instant::now() < t) {
                            continue;
                        }
                        let (data, origin) = (frame.data, frame.pending_origin.take());
                        frame.dirty = false;
                        let sender = self.sender.lock().expect("poisoned").clone();
                        let universe = self.universe;
                        let sent = tokio::task::spawn_blocking(move || sender(universe, &data)).await?;
                        if let Err(e) = sent {
                            failures += 1;
                            if last_fail_log.is_none_or(|t| t.elapsed() >= Duration::from_secs(10)) {
                                tracing::warn!(device = %self.name, error = %e, failures, "DMX send failed; retrying");
                                last_fail_log = Some(Instant::now());
                            }
                            frame.dirty = true;
                            frame.pending_origin = origin;
                            retry_at = Some(Instant::now() + self.keepalive.min(Duration::from_secs(1)));
                            continue;
                        }
                        if failures > 0 {
                            tracing::info!(device = %self.name, failures, "DMX output recovered");
                            failures = 0;
                            last_fail_log = None;
                        }
                        retry_at = None;
                        last_sent = Some(Instant::now());
                        let mut st = self.stats.lock().expect("poisoned");
                        st.frames_sent += 1;
                        if let Some(o) = origin {
                            st.record(&self.name, o.elapsed());
                        }
                        st.report(&self.name, &mut last_report);
                    }
                }
            }
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::value::Value;

    type Sent = Arc<Mutex<Vec<(u16, Vec<u8>)>>>;

    fn adapter(bus: &Bus) -> (Arc<OlaAdapter>, Sent) {
        adapter_with(bus, 60.0)
    }

    fn adapter_with(bus: &Bus, keepalive: f64) -> (Arc<OlaAdapter>, Sent) {
        let cfg: DeviceConfig = serde_json::from_str(&format!(
            r#"{{"adapter":"ola","fps":200,"keepalive":{keepalive}}}"#
        ))
        .unwrap();
        let a = Arc::new(OlaAdapter::new("rig", &cfg, bus.clone()).unwrap());
        let sent = Arc::new(Mutex::new(Vec::new()));
        let s2 = sent.clone();
        a.set_sender(Arc::new(move |u, d| {
            s2.lock().unwrap().push((u, d.to_vec()));
            Ok(())
        }));
        (a, sent)
    }

    #[test]
    fn frame_apply() {
        let mut f = DmxFrame::default();
        f.apply(&Event::new(
            "/dmx/out/rig/510",
            vec![300.into(), 128.6.into(), 7.into(), 9.into()],
        ))
        .unwrap();
        assert_eq!(&f.data[509..512], &[255, 129, 7]);
        assert!(f.dirty);
        assert!(
            f.apply(&Event::new("/dmx/out/rig/0", vec![1.into()]))
                .is_err()
        );
        assert!(
            f.apply(&Event::new("/dmx/out/rig/1", vec![Value::Str("x".into())]))
                .is_err()
        );
    }

    #[tokio::test]
    async fn blackout_then_changed_frame_with_latency() {
        let bus = Bus::new();
        let (a, sent) = adapter(&bus);
        let task = tokio::spawn(a.clone().run());
        tokio::time::sleep(Duration::from_millis(30)).await;
        bus.emit("/dmx/out/rig/1", vec![255.into(), 10.into()]);
        tokio::time::sleep(Duration::from_millis(60)).await;
        task.abort();
        let sent = sent.lock().unwrap();
        assert_eq!(sent.len(), 2, "blackout + one change");
        assert_eq!(sent[0].1, vec![0u8; 512]);
        assert_eq!(sent[1].0, 1);
        assert_eq!(&sent[1].1[..3], &[255, 10, 0]);
        let st = a.stats.lock().unwrap();
        assert_eq!(st.latencies.len(), 1);
        assert!(st.latencies[0] < Duration::from_millis(50));
    }

    #[tokio::test]
    async fn keeps_going_after_send_failure() {
        let bus = Bus::new();
        let (a, _) = adapter_with(&bus, 0.05);
        let calls = Arc::new(Mutex::new(Vec::<Vec<u8>>::new()));
        let c2 = calls.clone();
        a.set_sender(Arc::new(move |_, d| {
            let mut c = c2.lock().unwrap();
            c.push(d.to_vec());
            if c.len() == 1 {
                anyhow::bail!("olad down")
            } else {
                Ok(())
            }
        }));
        let task = tokio::spawn(a.clone().run());
        tokio::time::sleep(Duration::from_millis(30)).await;
        bus.emit("/dmx/out/rig/1", vec![99.into()]);
        tokio::time::sleep(Duration::from_millis(60)).await;
        task.abort();
        assert_eq!(calls.lock().unwrap().last().unwrap()[0], 99);
    }

    #[test]
    fn http_sender_posts_set_dmx() {
        use std::io::{Read, Write};
        let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
        let port = listener.local_addr().unwrap().port();
        let server = std::thread::spawn(move || {
            let (mut s, _) = listener.accept().unwrap();
            let mut buf = vec![0u8; 8192];
            let mut req = Vec::new();
            loop {
                let n = s.read(&mut buf).unwrap();
                req.extend_from_slice(&buf[..n]);
                let text = String::from_utf8_lossy(&req);
                if let Some(i) = text.find("\r\n\r\n") {
                    let len: usize = text
                        .lines()
                        .find_map(|l| {
                            l.to_ascii_lowercase()
                                .strip_prefix("content-length:")
                                .map(|v| v.trim().parse().unwrap())
                        })
                        .unwrap_or(0);
                    if req.len() >= i + 4 + len {
                        break;
                    }
                }
            }
            s.write_all(b"HTTP/1.1 200 OK\r\ncontent-length: 2\r\n\r\nok")
                .unwrap();
            String::from_utf8(req).unwrap()
        });
        http_sender(&format!("127.0.0.1:{port}"), Duration::from_secs(2))(3, &[1, 2, 3]).unwrap();
        let req = server.join().unwrap();
        assert!(req.starts_with("POST /set_dmx "), "{req}");
        assert!(req.ends_with("u=3&d=1%2C2%2C3"), "{req}");
    }
}
