//! `adapter: log` — logs every event sent to `/log/out/<device>/...`.
//! Handy for running a show with no hardware.

use std::sync::Arc;

use super::{Adapter, BoxFuture};
use crate::bus::{Bus, Subscription};

pub struct LogAdapter {
    name: String,
    /// Taken at creation, so events sent before `run` gets going are logged too.
    events: Subscription,
}

impl LogAdapter {
    pub fn new(name: &str, bus: Bus) -> anyhow::Result<Self> {
        Ok(Self {
            name: name.to_owned(),
            events: bus.subscribe(&format!("/log/out/{name}/..."), 1024, format!("log:{name}"))?,
        })
    }
}

impl Adapter for LogAdapter {
    fn name(&self) -> &str {
        &self.name
    }

    fn run(self: Arc<Self>) -> BoxFuture {
        Box::pin(async move {
            loop {
                let ev = self.events.recv().await;
                let args: Vec<String> = ev.args.iter().map(ToString::to_string).collect();
                let latency_ms = ev.latency().map(|d| (d.as_secs_f64() * 1e6).round() / 1e3);
                tracing::info!(device = %self.name, address = %ev.address, args = ?args, latency_ms, "out");
            }
        })
    }
}
