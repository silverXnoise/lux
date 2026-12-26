//! Show runner: wires a show's clock, devices and mappings onto the bus.

use std::collections::BTreeMap;
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Duration;

use tokio::task::JoinHandle;

use crate::adapters::{self, Adapter, Supervisor};
use crate::bus::{Bus, Event};
use crate::clock::Clock;
use crate::expr::context_for;
use crate::show::{Arg, Mapping, Show};

#[derive(Default)]
pub struct Counters {
    pub fired: AtomicU64,
    pub errors: AtomicU64,
}

/// Apply one mapping to one event, publishing its actions.
pub fn apply(bus: &Bus, mapping: &Mapping, ev: &Event, counters: &Counters) {
    let ctx = context_for(ev);
    let result = (|| -> Result<(), crate::expr::ExprError> {
        if let Some(when) = &mapping.when {
            if !when.eval_bool(&ctx)? {
                return Ok(());
            }
        }
        let origin = ev.origin_or_ts();
        for action in &mapping.actions {
            let args = action
                .args
                .iter()
                .map(|a| match a {
                    Arg::Const(v) => Ok(v.clone()),
                    Arg::Expr(e) => e.eval(&ctx),
                })
                .collect::<Result<Vec<_>, _>>()?;
            bus.publish(
                Event::new(action.address.clone(), args)
                    .with_origin(origin)
                    .with_source("mapping"),
            );
        }
        counters.fired.fetch_add(1, Ordering::Relaxed);
        Ok(())
    })();
    if let Err(e) = result {
        counters.errors.fetch_add(1, Ordering::Relaxed);
        tracing::warn!(on = %mapping.on, event = %ev.address, error = %e, "mapping failed");
    }
}

pub struct Runner {
    pub show: Show,
    pub bus: Bus,
    pub clock: Clock,
    pub adapters: BTreeMap<String, Arc<dyn Adapter>>,
    pub counters: Arc<Counters>,
    supervisor: Supervisor,
    tasks: Vec<JoinHandle<()>>,
}

impl Runner {
    pub fn new(show: Show) -> anyhow::Result<Self> {
        let bus = Bus::new();
        let clock = Clock::new(bus.clone(), show.clock.bpm, show.clock.beats_per_bar);
        let adapters = show
            .devices
            .iter()
            .map(|(n, cfg)| Ok((n.clone(), adapters::create(n, cfg, &bus)?)))
            .collect::<anyhow::Result<_>>()?;
        Ok(Self {
            show,
            bus,
            clock,
            adapters,
            counters: Arc::default(),
            supervisor: Supervisor::new(Duration::from_secs(5)),
            tasks: Vec::new(),
        })
    }

    /// Replace a device's adapter before starting (tests, simulators).
    pub fn replace_adapter(&mut self, name: &str, adapter: Arc<dyn Adapter>) {
        self.adapters.insert(name.to_owned(), adapter);
    }

    pub async fn start(&mut self) -> anyhow::Result<()> {
        tracing::info!(
            show = %self.show.name,
            devices = ?self.adapters.keys().collect::<Vec<_>>(),
            bpm = self.show.clock.bpm,
            "show starting"
        );
        for m in self.show.mappings.clone() {
            let sub = self.bus.subscribe(&m.on, 1024, format!("map:{}", m.on))?;
            let bus = self.bus.clone();
            let counters = self.counters.clone();
            self.tasks.push(tokio::spawn(async move {
                loop {
                    let ev = sub.recv().await;
                    apply(&bus, &m, &ev, &counters);
                }
            }));
        }
        for (name, adapter) in &self.adapters {
            if self.show.clock.source == *name {
                adapter.follow_clock(self.clock.clone());
            }
            self.supervisor.start(adapter.clone());
        }
        if self.show.clock.source == "internal" {
            let clock = self.clock.clone();
            self.tasks
                .push(tokio::spawn(async move { clock.run().await }));
            if self.show.clock.autostart {
                self.clock.start();
            }
        }
        tokio::task::yield_now().await;
        Ok(())
    }

    pub async fn stop(&mut self) {
        let stats = self.bus.stats();
        self.clock.stop();
        self.supervisor.stop().await;
        for t in self.tasks.drain(..) {
            t.abort();
            let _ = t.await;
        }
        let dropped: u64 = stats.iter().map(|s| s.dropped).sum();
        tracing::info!(
            fired = self.counters.fired.load(Ordering::Relaxed),
            errors = self.counters.errors.load(Ordering::Relaxed),
            published = self.bus.published(),
            dropped,
            "show stopped"
        );
    }

    /// Run for `duration`, or until Ctrl-C when `None`.
    pub async fn run(&mut self, duration: Option<Duration>) -> anyhow::Result<()> {
        self.start().await?;
        match duration {
            Some(d) => tokio::time::sleep(d).await,
            None => {
                let _ = tokio::signal::ctrl_c().await;
            }
        }
        self.stop().await;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::value::Value;

    fn show(yaml: &str) -> Show {
        Show::parse(yaml, None).unwrap()
    }

    #[tokio::test]
    async fn mapping_turns_note_into_dmx_with_origin() {
        let s = show(
            r#"
lux_show: 1
name: t
mappings:
  - on: /midi/in/*/note/*
    when: velocity > 0
    do: { set: /dmx/out/rig/1, value: "velocity * 2" }
"#,
        );
        let bus = Bus::new();
        let out = bus.subscribe("/dmx/out/rig/*", 16, "").unwrap();
        let counters = Counters::default();
        let note_on = Event::new("/midi/in/pads/note/36", vec![100.into()]);
        apply(&bus, &s.mappings[0], &note_on, &counters);
        apply(
            &bus,
            &s.mappings[0],
            &Event::new("/midi/in/pads/note/36", vec![0.into()]),
            &counters,
        );
        let evs = out.drain();
        assert_eq!(evs.len(), 1, "note-off filtered by `when`");
        assert_eq!(evs[0].args, vec![Value::Int(200)]);
        assert_eq!(evs[0].origin, Some(note_on.ts));
        assert!(evs[0].latency().is_some());
    }

    #[tokio::test(start_paused = true)]
    async fn runs_a_log_show() {
        let s = show(
            r#"
lux_show: 1
name: t
clock: { bpm: 600 }
devices: { console: { adapter: log } }
mappings:
  - on: /clock/beat
    do: { emit: /log/out/console/beat }
"#,
        );
        let mut r = Runner::new(s).unwrap();
        let seen = r.bus.subscribe("/log/out/console/beat", 64, "").unwrap();
        r.run(Some(Duration::from_millis(350))).await.unwrap(); // 10 beats/s
        assert!((3..=5).contains(&seen.len()), "{}", seen.len());
        assert_eq!(r.counters.errors.load(Ordering::Relaxed), 0);
    }

    /// Phase 1 exit check, simulated: MIDI note in → mapping → DMX frame out, latency recorded.
    #[tokio::test]
    async fn end_to_end_pad_to_dmx() {
        use crate::adapters::midi::MidiAdapter;
        use crate::adapters::ola::OlaAdapter;
        use std::sync::Mutex;

        let s = show(
            r#"
lux_show: 1
name: e2e
devices:
  pads: { adapter: midi, port: fake, direction: in }
  rig: { adapter: ola, fps: 200, keepalive: 60 }
mappings:
  - on: /midi/in/pads/note/36
    do: { set: /dmx/out/rig/1, value: "velocity * 2" }
"#,
        );
        let mut r = Runner::new(s.clone()).unwrap();
        // No real hardware: a MIDI adapter we feed by hand, and an OLA adapter with a fake sender.
        struct Idle;
        impl Adapter for Idle {
            fn name(&self) -> &str {
                "pads"
            }
            fn run(self: Arc<Self>) -> adapters::BoxFuture {
                Box::pin(std::future::pending())
            }
        }
        r.replace_adapter("pads", Arc::new(Idle));
        let pads = MidiAdapter::new("pads", &s.devices["pads"], r.bus.clone()).unwrap();
        let ola = Arc::new(OlaAdapter::new("rig", &s.devices["rig"], r.bus.clone()).unwrap());
        let sent = Arc::new(Mutex::new(Vec::<Vec<u8>>::new()));
        let s2 = sent.clone();
        ola.set_sender(Arc::new(move |_, d| {
            s2.lock().unwrap().push(d.to_vec());
            Ok(())
        }));
        r.replace_adapter("rig", ola.clone());
        r.start().await.unwrap();
        tokio::time::sleep(Duration::from_millis(30)).await;
        pads.dispatch(&[0x90, 36, 100]);
        tokio::time::sleep(Duration::from_millis(60)).await;
        r.stop().await;
        assert_eq!(sent.lock().unwrap().last().unwrap()[0], 200);
        let st = ola.stats.lock().unwrap();
        assert_eq!(st.latencies.len(), 1);
        assert!(
            st.latencies[0] < Duration::from_millis(50),
            "{:?}",
            st.latencies[0]
        );
    }
}
