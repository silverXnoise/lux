//! Master clock (issue #5).
//!
//! The clock counts MIDI-style ticks (24 per quarter note by default) and
//! publishes them on the bus:
//!
//! | Address | Args |
//! |---|---|
//! | `/clock/tick` | ticks |
//! | `/clock/beat` | beat, bar, beat_in_bar (0-based) |
//! | `/clock/bar` | bar |
//! | `/clock/start`, `/clock/stop`, `/clock/continue` | — |
//! | `/clock/tempo` | bpm |
//!
//! Two sources drive it:
//!
//! - **internal**: [`Clock::run`] schedules every tick from a fixed origin, so
//!   timer latency never accumulates into drift, and re-anchors whenever the
//!   tempo or transport changes;
//! - **external MIDI clock**: [`MidiClockIn`] parses incoming realtime bytes
//!   and calls [`Clock::tick`], estimating tempo from tick intervals.
//!
//! [`MidiClockOut`] turns clock events back into MIDI realtime bytes.

use std::collections::VecDeque;
use std::fmt;
use std::sync::{Arc, Mutex};
use std::time::Duration;

use tokio::sync::Notify;
use tokio::time::Instant;

use crate::bus::{Bus, Event, Subscription};
use crate::value::Value;

pub const PPQ: u32 = 24;

pub const MIDI_CLOCK: u8 = 0xF8;
pub const MIDI_START: u8 = 0xFA;
pub const MIDI_CONTINUE: u8 = 0xFB;
pub const MIDI_STOP: u8 = 0xFC;
pub const MIDI_SPP: u8 = 0xF2;

/// Musical position derived from a tick count. Bars and beats are 0-based.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Position {
    pub ticks: u64,
    pub ppq: u32,
    pub beats_per_bar: u32,
}

impl Position {
    pub fn beat(&self) -> u64 {
        self.ticks / u64::from(self.ppq)
    }
    pub fn bar(&self) -> u64 {
        self.beat() / u64::from(self.beats_per_bar)
    }
    pub fn beat_in_bar(&self) -> u64 {
        self.beat() % u64::from(self.beats_per_bar)
    }
    /// Fraction of the current beat elapsed, 0.0–1.0.
    pub fn phase(&self) -> f64 {
        (self.ticks % u64::from(self.ppq)) as f64 / f64::from(self.ppq)
    }
    pub fn beats(&self) -> f64 {
        self.ticks as f64 / f64::from(self.ppq)
    }
}

impl fmt::Display for Position {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            f,
            "{}.{}.{:02}",
            self.bar() + 1,
            self.beat_in_bar() + 1,
            self.ticks % u64::from(self.ppq)
        )
    }
}

#[derive(Debug)]
struct State {
    bpm: f64,
    ticks: u64,
    running: bool,
    last_tick: Option<Instant>,
}

struct Inner {
    bus: Bus,
    ppq: u32,
    beats_per_bar: u32,
    state: Mutex<State>,
    changed: Notify,
}

/// The master clock. Cheap to clone; clones share state.
#[derive(Clone)]
pub struct Clock {
    inner: Arc<Inner>,
}

impl Clock {
    pub fn new(bus: Bus, bpm: f64, beats_per_bar: u32) -> Self {
        Self::with_ppq(bus, bpm, beats_per_bar, PPQ)
    }

    pub fn with_ppq(bus: Bus, bpm: f64, beats_per_bar: u32, ppq: u32) -> Self {
        assert!(bpm > 0.0, "bpm must be positive");
        assert!(ppq > 0 && beats_per_bar > 0);
        Self {
            inner: Arc::new(Inner {
                bus,
                ppq,
                beats_per_bar,
                state: Mutex::new(State {
                    bpm,
                    ticks: 0,
                    running: false,
                    last_tick: None,
                }),
                changed: Notify::new(),
            }),
        }
    }

    fn state(&self) -> std::sync::MutexGuard<'_, State> {
        self.inner.state.lock().expect("clock state poisoned")
    }

    pub fn ppq(&self) -> u32 {
        self.inner.ppq
    }

    pub fn bpm(&self) -> f64 {
        self.state().bpm
    }

    /// Change tempo; ignored unless positive. Publishes `/clock/tempo` on change.
    pub fn set_bpm(&self, bpm: f64) {
        if bpm.is_nan() || bpm <= 0.0 {
            return;
        }
        {
            let mut s = self.state();
            if (s.bpm - bpm).abs() < 1e-6 {
                return;
            }
            s.bpm = bpm;
        }
        self.emit("/clock/tempo", vec![bpm.into()]);
        self.inner.changed.notify_one();
    }

    pub fn tick_duration(&self) -> Duration {
        Duration::from_secs_f64(60.0 / (self.bpm() * f64::from(self.inner.ppq)))
    }

    pub fn ticks(&self) -> u64 {
        self.state().ticks
    }

    pub fn is_running(&self) -> bool {
        self.state().running
    }

    pub fn last_tick(&self) -> Option<Instant> {
        self.state().last_tick
    }

    pub fn position(&self) -> Position {
        Position {
            ticks: self.ticks(),
            ppq: self.inner.ppq,
            beats_per_bar: self.inner.beats_per_bar,
        }
    }

    /// Start from the top (bar 1).
    pub fn start(&self) {
        {
            let mut s = self.state();
            s.ticks = 0;
            s.running = true;
        }
        self.emit("/clock/start", vec![]);
        self.inner.changed.notify_one();
    }

    pub fn stop(&self) {
        self.state().running = false;
        self.emit("/clock/stop", vec![]);
        self.inner.changed.notify_one();
    }

    /// Continue from the current position.
    pub fn resume(&self) {
        self.state().running = true;
        self.emit("/clock/continue", vec![]);
        self.inner.changed.notify_one();
    }

    pub fn locate(&self, ticks: u64) {
        self.state().ticks = ticks;
        self.inner.changed.notify_one();
    }

    /// Advance one tick and publish. Called by [`Clock::run`] or an external source.
    pub fn tick(&self) {
        let pos = {
            let mut s = self.state();
            if !s.running {
                return;
            }
            s.last_tick = Some(Instant::now());
            let pos = Position {
                ticks: s.ticks,
                ppq: self.inner.ppq,
                beats_per_bar: self.inner.beats_per_bar,
            };
            s.ticks += 1;
            pos
        };
        self.emit("/clock/tick", vec![Value::Int(pos.ticks as i64)]);
        if pos.ticks % u64::from(pos.ppq) == 0 {
            let (beat, bar, bib) = (
                pos.beat() as i64,
                pos.bar() as i64,
                pos.beat_in_bar() as i64,
            );
            self.emit("/clock/beat", vec![beat.into(), bar.into(), bib.into()]);
            if bib == 0 {
                self.emit("/clock/bar", vec![bar.into()]);
            }
        }
    }

    /// Drive the clock from its internal tempo until the task is cancelled.
    pub async fn run(&self) {
        loop {
            if !self.is_running() {
                self.inner.changed.notified().await;
                continue;
            }
            let origin = Instant::now();
            let origin_ticks = self.ticks();
            let tick = self.tick_duration();
            loop {
                let done = self.ticks() - origin_ticks;
                let target = origin + tick.mul_f64(done as f64);
                tokio::select! {
                    () = tokio::time::sleep_until(target) => {
                        if !self.is_running() { break; }
                        self.tick();
                    }
                    () = self.inner.changed.notified() => break, // re-anchor
                }
            }
        }
    }

    fn emit(&self, address: &str, args: Vec<Value>) {
        let ev = Event::new(address, args)
            .at(Instant::now().into_std())
            .with_source("clock");
        self.inner.bus.publish(ev);
    }
}

/// Follow an external MIDI clock: feed it raw realtime status bytes.
pub struct MidiClockIn {
    clock: Clock,
    intervals: VecDeque<Duration>,
    window: usize,
    last: Option<Instant>,
}

impl MidiClockIn {
    pub fn new(clock: Clock) -> Self {
        Self {
            clock,
            intervals: VecDeque::new(),
            window: 24,
            last: None,
        }
    }

    pub fn feed(&mut self, status: u8, data: &[u8]) {
        self.feed_at(status, data, Instant::now());
    }

    pub fn feed_at(&mut self, status: u8, data: &[u8], now: Instant) {
        match status {
            MIDI_CLOCK => {
                if let Some(last) = self.last {
                    if self.intervals.len() == self.window {
                        self.intervals.pop_front();
                    }
                    self.intervals.push_back(now - last);
                    if self.intervals.len() >= 6 {
                        let avg =
                            self.intervals.iter().sum::<Duration>() / self.intervals.len() as u32;
                        let bpm = 60.0 / (avg.as_secs_f64() * f64::from(self.clock.ppq()));
                        if (bpm - self.clock.bpm()).abs() > 0.05 {
                            self.clock.set_bpm((bpm * 100.0).round() / 100.0);
                        }
                    }
                }
                self.last = Some(now);
                self.clock.tick();
            }
            MIDI_START => {
                self.reset();
                self.clock.start();
            }
            MIDI_CONTINUE => {
                self.reset();
                self.clock.resume();
            }
            MIDI_STOP => self.clock.stop(),
            MIDI_SPP if data.len() >= 2 => {
                let sixteenths = u64::from(data[0]) | (u64::from(data[1]) << 7);
                self.clock
                    .locate(sixteenths * u64::from(self.clock.ppq() / 4));
            }
            _ => {}
        }
    }

    fn reset(&mut self) {
        self.intervals.clear();
        self.last = None;
    }
}

/// Translate clock bus events into MIDI realtime bytes.
pub struct MidiClockOut;

impl MidiClockOut {
    pub const PATTERN: &'static str = "/clock/{tick,start,stop,continue}";

    pub fn byte_for(ev: &Event) -> Option<u8> {
        match ev.last_part() {
            "tick" => Some(MIDI_CLOCK),
            "start" => Some(MIDI_START),
            "stop" => Some(MIDI_STOP),
            "continue" => Some(MIDI_CONTINUE),
            _ => None,
        }
    }

    /// Forward clock events from `sub` to `send` until cancelled.
    pub async fn run(sub: Subscription, mut send: impl FnMut(u8)) {
        loop {
            if let Some(b) = Self::byte_for(&sub.recv().await) {
                send(b);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn args_of(sub: &Subscription) -> Vec<Vec<Value>> {
        sub.drain().into_iter().map(|e| e.args).collect()
    }

    #[test]
    fn position_math() {
        let p = Position {
            ticks: 24 * 4 * 2 + 24 * 3 + 12,
            ppq: 24,
            beats_per_bar: 4,
        };
        assert_eq!((p.bar(), p.beat_in_bar(), p.phase()), (2, 3, 0.5));
        assert_eq!(p.to_string(), "3.4.12");
    }

    #[tokio::test]
    async fn ticks_publish_beats_and_bars() {
        let bus = Bus::new();
        let beats = bus.subscribe("/clock/beat", 64, "").unwrap();
        let bars = bus.subscribe("/clock/bar", 64, "").unwrap();
        let clock = Clock::new(bus, 120.0, 4);
        clock.tick(); // not running: ignored
        assert_eq!(clock.ticks(), 0);
        clock.start();
        for _ in 0..24 * 8 {
            clock.tick();
        }
        let beat_nums: Vec<_> = args_of(&beats).into_iter().map(|a| a[0].clone()).collect();
        assert_eq!(beat_nums, (0..8).map(Value::Int).collect::<Vec<_>>());
        assert_eq!(
            args_of(&bars),
            vec![vec![Value::Int(0)], vec![Value::Int(1)]]
        );
    }

    #[tokio::test(start_paused = true)]
    async fn internal_clock_is_drift_free() {
        let bus = Bus::new();
        let clock = Clock::new(bus, 120.0, 4); // 48 ticks/s
        let c2 = clock.clone();
        let task = tokio::spawn(async move { c2.run().await });
        clock.start();
        tokio::time::sleep(Duration::from_secs(10)).await;
        // first tick fires at t=0, so 10 s holds 481 ticks; allow the boundary tick
        let t = clock.ticks();
        assert!((480..=481).contains(&t), "{t}");
        task.abort();
    }

    #[tokio::test(start_paused = true)]
    async fn tempo_change_and_stop() {
        let bus = Bus::new();
        let clock = Clock::new(bus, 60.0, 4); // 24 ticks/s
        let c2 = clock.clone();
        let task = tokio::spawn(async move { c2.run().await });
        clock.start();
        tokio::time::sleep(Duration::from_millis(1010)).await;
        let a = clock.ticks();
        clock.set_bpm(120.0); // 48 ticks/s
        tokio::time::sleep(Duration::from_millis(1000)).await;
        let gained = clock.ticks() - a;
        assert!((47..=49).contains(&gained), "{gained}");
        clock.stop();
        let b = clock.ticks();
        tokio::time::sleep(Duration::from_secs(1)).await;
        assert_eq!(clock.ticks(), b);
        task.abort();
    }

    #[tokio::test(start_paused = true)]
    async fn midi_clock_in_follows_tempo_and_transport() {
        let bus = Bus::new();
        let clock = Clock::new(bus, 120.0, 4);
        let mut f = MidiClockIn::new(clock.clone());
        let mut now = Instant::now();
        f.feed_at(MIDI_START, &[], now);
        let interval = Duration::from_secs_f64(60.0 / (140.0 * 24.0));
        for _ in 0..48 {
            f.feed_at(MIDI_CLOCK, &[], now);
            now += interval;
        }
        assert_eq!(clock.ticks(), 48);
        assert!((clock.bpm() - 140.0).abs() < 0.1, "{}", clock.bpm());
        f.feed_at(MIDI_STOP, &[], now);
        f.feed_at(MIDI_CLOCK, &[], now);
        assert_eq!(clock.ticks(), 48);
        f.feed_at(MIDI_SPP, &[16, 0], now); // 16 sixteenths = bar 2
        f.feed_at(MIDI_CONTINUE, &[], now);
        assert_eq!(clock.position().bar(), 1);
    }

    #[tokio::test]
    async fn midi_clock_out_bytes() {
        let bus = Bus::new();
        let sub = bus.subscribe(MidiClockOut::PATTERN, 64, "").unwrap();
        let clock = Clock::new(bus, 120.0, 4);
        clock.start();
        clock.tick();
        clock.stop();
        let bytes: Vec<u8> = sub
            .drain()
            .iter()
            .filter_map(MidiClockOut::byte_for)
            .collect();
        assert_eq!(bytes, vec![MIDI_START, MIDI_CLOCK, MIDI_STOP]);
    }
}
