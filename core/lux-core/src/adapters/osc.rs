//! `adapter: osc` — OSC over UDP (rosc + tokio).
//!
//! ```yaml
//! touch: { adapter: osc, listen: "0.0.0.0:9000", send: "192.168.1.20:9001" }
//! ```
//!
//! Incoming `/foo/bar 1 2` is published as `/osc/in/<dev>/foo/bar 1 2`
//! (bundles are unpacked). Anything published to `/osc/out/<dev>/foo/bar` is
//! sent as `/foo/bar`.

use std::net::SocketAddr;
use std::sync::{Arc, Mutex};

use rosc::{OscMessage, OscPacket, OscType};
use tokio::net::UdpSocket;

use super::{Adapter, BoxFuture, LATE};
use crate::bus::{Bus, Event, Subscription};
use crate::show::DeviceConfig;
use crate::value::Value;

fn from_osc(a: &OscType) -> Option<Value> {
    Some(match a {
        OscType::Int(i) => Value::Int(i64::from(*i)),
        OscType::Long(i) => Value::Int(*i),
        OscType::Float(f) => Value::Float(f64::from(*f)),
        OscType::Double(f) => Value::Float(*f),
        OscType::String(s) => Value::Str(s.clone()),
        OscType::Bool(b) => Value::Bool(*b),
        _ => return None,
    })
}

fn to_osc(v: &Value) -> OscType {
    match v {
        Value::Int(i) => i32::try_from(*i).map_or(OscType::Long(*i), OscType::Int),
        Value::Float(f) => OscType::Float(*f as f32),
        Value::Str(s) => OscType::String(s.clone()),
        Value::Bool(b) => OscType::Bool(*b),
    }
}

fn publish_packet(bus: &Bus, device: &str, p: OscPacket) {
    match p {
        OscPacket::Message(m) => {
            let args = m.args.iter().filter_map(from_osc).collect();
            bus.publish(
                Event::new(format!("/osc/in/{device}{}", m.addr), args).with_source(device),
            );
        }
        OscPacket::Bundle(b) => {
            for inner in b.content {
                publish_packet(bus, device, inner);
            }
        }
    }
}

pub struct OscAdapter {
    name: String,
    cfg: DeviceConfig,
    bus: Bus,
    outgoing: Subscription,
    /// Address actually bound (useful with port 0).
    pub bound: Mutex<Option<SocketAddr>>,
}

impl OscAdapter {
    pub fn new(name: &str, cfg: &DeviceConfig, bus: Bus) -> anyhow::Result<Self> {
        Ok(Self {
            name: name.to_owned(),
            cfg: cfg.clone(),
            outgoing: bus.subscribe(
                &format!("/osc/out/{name}/..."),
                1024,
                format!("osc-out:{name}"),
            )?,
            bus,
            bound: Mutex::new(None),
        })
    }

    pub fn bound(&self) -> Option<SocketAddr> {
        *self.bound.lock().expect("poisoned")
    }
}

impl Adapter for OscAdapter {
    fn name(&self) -> &str {
        &self.name
    }

    fn run(self: Arc<Self>) -> BoxFuture {
        Box::pin(async move {
            let listen = match self.cfg.str("listen") {
                Some(addr) => {
                    let sock = UdpSocket::bind(addr).await?;
                    let local = sock.local_addr()?;
                    *self.bound.lock().expect("poisoned") = Some(local);
                    tracing::info!(device = %self.name, addr = %local, "OSC listening");
                    Some(sock)
                }
                None => None,
            };
            let send = match self.cfg.str("send") {
                Some(target) => {
                    let target: SocketAddr = tokio::net::lookup_host(target)
                        .await?
                        .next()
                        .ok_or_else(|| anyhow::anyhow!("can't resolve {target}"))?;
                    let bind = if target.is_ipv4() {
                        "0.0.0.0:0"
                    } else {
                        "[::]:0"
                    };
                    Some((UdpSocket::bind(bind).await?, target))
                }
                None => None,
            };
            let prefix = format!("/osc/out/{}", self.name);
            self.outgoing.discard_older_than(LATE);
            let mut buf = vec![0u8; 65_536];
            loop {
                tokio::select! {
                    r = async { listen.as_ref().unwrap().recv_from(&mut buf).await }, if listen.is_some() => {
                        let (n, _) = r?;
                        match rosc::decoder::decode_udp(&buf[..n]) {
                            Ok((_, p)) => publish_packet(&self.bus, &self.name, p),
                            Err(e) => tracing::warn!(device = %self.name, error = ?e, "bad OSC packet"),
                        }
                    }
                    ev = self.outgoing.recv(), if send.is_some() => {
                        let (sock, target) = send.as_ref().unwrap();
                        let addr = ev.address.strip_prefix(&prefix).filter(|a| !a.is_empty()).unwrap_or("/");
                        let msg = OscPacket::Message(OscMessage { addr: addr.to_owned(), args: ev.args.iter().map(to_osc).collect() });
                        match rosc::encoder::encode(&msg) {
                            Ok(bytes) => { sock.send_to(&bytes, target).await?; }
                            Err(e) => tracing::warn!(device = %self.name, error = ?e, "OSC encode failed"),
                        }
                    }
                    else => std::future::pending::<()>().await,
                }
            }
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Duration;

    fn cfg(json: &str) -> DeviceConfig {
        serde_json::from_str(json).unwrap()
    }

    #[tokio::test]
    async fn udp_loopback() {
        let bus = Bus::new();
        let rx = Arc::new(
            OscAdapter::new(
                "rx",
                &cfg(r#"{"adapter":"osc","listen":"127.0.0.1:0"}"#),
                bus.clone(),
            )
            .unwrap(),
        );
        let rx_task = tokio::spawn(rx.clone().run());
        let port = loop {
            if let Some(a) = rx.bound() {
                break a.port();
            }
            tokio::time::sleep(Duration::from_millis(5)).await;
        };
        let tx_cfg = format!(r#"{{"adapter":"osc","send":"127.0.0.1:{port}"}}"#);
        let tx = Arc::new(OscAdapter::new("tx", &cfg(&tx_cfg), bus.clone()).unwrap());
        let inbox = bus.subscribe("/osc/in/rx/...", 16, "").unwrap();
        // Older than the outage limit, so it must not go out.
        let mut stale = Event::new("/osc/out/tx/stale", vec![]);
        if let Some(ts) = stale.ts.checked_sub(LATE * 2) {
            stale.ts = ts;
            bus.publish(stale);
        }
        // Sent before the output opens, like the first beat of a show.
        bus.emit(
            "/osc/out/tx/lux/go",
            vec![1.into(), 0.5.into(), "hi".into()],
        );
        let tx_task = tokio::spawn(tx.run());
        let ev = tokio::time::timeout(Duration::from_secs(2), inbox.recv())
            .await
            .unwrap();
        assert_eq!(ev.address, "/osc/in/rx/lux/go");
        assert_eq!(
            ev.args,
            vec![Value::Int(1), Value::Float(0.5), Value::Str("hi".into())]
        );
        rx_task.abort();
        tx_task.abort();
    }
}
