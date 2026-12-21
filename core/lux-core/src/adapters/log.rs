//! `adapter: log` — logs every event sent to `/log/out/<device>/...`.
//! Handy for running a show with no hardware.

use std::sync::Arc;

use super::{Adapter, BoxFuture};
use crate::bus::Bus;

pub struct LogAdapter {
    name: String,
    bus: Bus,
}

impl LogAdapter {
    pub fn new(name: &str, bus: Bus) -> Self {
        Self {
            name: name.to_owned(),
            bus,
        }
    }
}

impl Adapter for LogAdapter {
    fn name(&self) -> &str {
        &self.name
    }

    fn run(self: Arc<Self>) -> BoxFuture {
        Box::pin(async move {
            let sub = self.bus.subscribe(
                &format!("/log/out/{}/...", self.name),
                1024,
                format!("log:{}", self.name),
            )?;
            loop {
                let ev = sub.recv().await;
                let args: Vec<String> = ev.args.iter().map(ToString::to_string).collect();
                let latency_ms = ev.latency().map(|d| (d.as_secs_f64() * 1e6).round() / 1e3);
                tracing::info!(device = %self.name, address = %ev.address, args = ?args, latency_ms, "out");
            }
        })
    }
}
