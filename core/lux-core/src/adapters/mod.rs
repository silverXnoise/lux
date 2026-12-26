//! Device adapters. Each runs as its own supervised task: an error or panic
//! restarts that adapter only, never the core.

use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Duration;

use tokio::task::JoinHandle;

use crate::bus::Bus;
use crate::clock::Clock;
use crate::show::DeviceConfig;

pub mod laser;
pub mod log;
pub mod midi;
pub mod netdmx;
pub mod ola;
pub mod osc;

/// How old an event may be and still go out once an OSC or MIDI output opens:
/// long enough for the first cue of a show, too short to replay an outage.
const LATE: Duration = Duration::from_secs(2);

pub type BoxFuture = Pin<Box<dyn Future<Output = anyhow::Result<()>> + Send + 'static>>;

/// One device. Talks to the rest of Lux only through the bus.
///
/// Inputs publish under `/<kind>/in/<device>/...`; outputs subscribe to
/// `/<kind>/out/<device>/...`. Outputs subscribe when they are created, not in
/// `run`, or a show's first cue would be lost while the device is still opening.
pub trait Adapter: Send + Sync + 'static {
    fn name(&self) -> &str;
    /// Run until done or failed. Called again (on the same instance) after a crash.
    fn run(self: Arc<Self>) -> BoxFuture;
    /// Called when the show's clock source names this device.
    fn follow_clock(&self, _clock: Clock) {}
}

/// Create the adapter a device config asks for.
pub fn create(name: &str, cfg: &DeviceConfig, bus: &Bus) -> anyhow::Result<Arc<dyn Adapter>> {
    match cfg.adapter.as_str() {
        "artnet" | "sacn" => Ok(Arc::new(netdmx::NetDmxAdapter::new(
            name,
            cfg,
            bus.clone(),
        )?)),
        "laser" => Ok(Arc::new(laser::LaserAdapter::new(name, cfg, bus.clone())?)),
        "log" => Ok(Arc::new(log::LogAdapter::new(name, bus.clone())?)),
        "midi" => Ok(Arc::new(midi::MidiAdapter::new(name, cfg, bus.clone())?)),
        "ola" => Ok(Arc::new(ola::OlaAdapter::new(name, cfg, bus.clone())?)),
        "osc" => Ok(Arc::new(osc::OscAdapter::new(name, cfg, bus.clone())?)),
        other => anyhow::bail!("device {name:?}: unknown adapter {other:?}"),
    }
}

/// Aborts the wrapped task when dropped, so cancelling a supervisor also
/// cancels the adapter it is running.
struct AbortOnDrop(JoinHandle<anyhow::Result<()>>);

impl Drop for AbortOnDrop {
    fn drop(&mut self) {
        self.0.abort();
    }
}

#[derive(Default)]
pub struct Supervisor {
    tasks: Vec<(String, JoinHandle<()>, Arc<AtomicU64>)>,
    pub max_backoff: Duration,
}

impl Supervisor {
    pub fn new(max_backoff: Duration) -> Self {
        Self {
            tasks: Vec::new(),
            max_backoff,
        }
    }

    pub fn start(&mut self, adapter: Arc<dyn Adapter>) {
        let restarts = Arc::new(AtomicU64::new(0));
        let name = adapter.name().to_owned();
        let max = self.max_backoff;
        let counter = restarts.clone();
        let handle = tokio::spawn(async move {
            let mut backoff = Duration::from_millis(100).min(max);
            loop {
                let mut inner = AbortOnDrop(tokio::spawn(adapter.clone().run()));
                let outcome = (&mut inner.0).await;
                match outcome {
                    Ok(Ok(())) => {
                        tracing::info!(device = adapter.name(), "adapter exited");
                        return;
                    }
                    Ok(Err(e)) => {
                        tracing::error!(device = adapter.name(), error = %e, backoff_ms = backoff.as_millis() as u64, "adapter failed, restarting");
                    }
                    Err(e) if e.is_panic() => {
                        tracing::error!(
                            device = adapter.name(),
                            backoff_ms = backoff.as_millis() as u64,
                            "adapter panicked, restarting"
                        );
                    }
                    Err(_) => return, // cancelled
                }
                counter.fetch_add(1, Ordering::Relaxed);
                tokio::time::sleep(backoff).await;
                backoff = (backoff * 2).min(max);
            }
        });
        self.tasks.push((name, handle, restarts));
    }

    pub fn restarts(&self, name: &str) -> Option<u64> {
        self.tasks
            .iter()
            .find(|(n, _, _)| n == name)
            .map(|(_, _, r)| r.load(Ordering::Relaxed))
    }

    pub async fn stop(&mut self) {
        for (_, h, _) in &self.tasks {
            h.abort();
        }
        for (_, h, _) in self.tasks.drain(..) {
            let _ = h.await;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::AtomicU32;

    struct Flaky {
        runs: AtomicU32,
    }

    impl Adapter for Flaky {
        fn name(&self) -> &str {
            "flaky"
        }
        fn run(self: Arc<Self>) -> BoxFuture {
            Box::pin(async move {
                let n = self.runs.fetch_add(1, Ordering::SeqCst);
                match n {
                    0 => anyhow::bail!("boom"),
                    1 => panic!("kaboom"),
                    _ => std::future::pending().await,
                }
            })
        }
    }

    #[tokio::test(start_paused = true)]
    async fn restarts_after_error_and_panic() {
        let flaky = Arc::new(Flaky {
            runs: AtomicU32::new(0),
        });
        let mut sup = Supervisor::new(Duration::from_millis(10));
        sup.start(flaky.clone());
        tokio::time::sleep(Duration::from_secs(1)).await;
        assert_eq!(flaky.runs.load(Ordering::SeqCst), 3);
        assert_eq!(sup.restarts("flaky"), Some(2));
        sup.stop().await;
    }
}
