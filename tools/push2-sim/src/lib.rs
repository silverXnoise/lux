//! A pretend Ableton Push 2, for building and testing without the hardware.
//!
//! The panel is a web page. Software reaches the Push over one TCP connection
//! that stands in for its USB cable: both MIDI ports and the display. Each
//! packet, in both directions, is one byte for its [kind](wire), its length as
//! four bytes with the highest first, and that many bytes:
//!
//! | Kind | What |
//! |---|---|
//! | 1 | one whole MIDI message on the Live port |
//! | 2 | one whole MIDI message on the User port |
//! | 3 | one display frame, exactly as it goes over USB: the header, then 160 lines |
//! | 4 | captions for the panel, as JSON. A real Push has none. |

pub mod device;
pub mod window;

use std::net::{IpAddr, Ipv4Addr, SocketAddr};
use std::sync::atomic::{AtomicU64, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, MutexGuard};
use std::time::Duration;

use device::{Device, Port, Touch};
use futures_util::{SinkExt, StreamExt};
use serde_json::{Value, json};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio::sync::{broadcast, watch};
use tokio_tungstenite::tungstenite::{self, Message};

/// The packet kinds of the TCP link.
pub mod wire {
    pub const LIVE: u8 = 1;
    pub const USER: u8 = 2;
    pub const FRAME: u8 = 3;
    pub const CAPTIONS: u8 = 4;
}

pub const WIDTH: usize = 960;
pub const HEIGHT: usize = 160;
const LINE: usize = 2048;
const HEADER: [u8; 16] = [0xFF, 0xCC, 0xAA, 0x88, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
/// The size of a display frame on the USB cable.
pub const FRAME_SIZE: usize = HEADER.len() + LINE * HEIGHT;
const SHAPING: [u8; 4] = [0xE7, 0xF3, 0xE7, 0xFF];
/// A Push goes dark when no picture comes for this long.
const DARK_AFTER: Duration = Duration::from_secs(2);
const PAGE: &str = include_str!("push2.html");

/// The pixels of a frame, 16 bits each with the lowest byte first: five bits
/// of red at the bottom, then six of green and five of blue.
pub fn decode_frame(usb: &[u8]) -> Result<Vec<u8>, String> {
    if usb.len() != FRAME_SIZE {
        return Err(format!(
            "a display frame has {FRAME_SIZE} bytes, not {}",
            usb.len()
        ));
    }
    let (header, lines) = usb.split_at(HEADER.len());
    if header != HEADER {
        return Err("the display frame has the wrong header".into());
    }
    Ok(lines
        .chunks_exact(LINE)
        .flat_map(|l| {
            l[..WIDTH * 2]
                .iter()
                .enumerate()
                .map(|(i, b)| b ^ SHAPING[i % 4])
        })
        .collect())
}

pub struct Simulator {
    device: Mutex<Device>,
    captions: Mutex<Value>,
    to_hosts: broadcast::Sender<device::Sent>,
    to_windows: broadcast::Sender<String>,
    frame: watch::Sender<Arc<Vec<u8>>>,
    frames: AtomicU64,
    hosts: AtomicUsize,
    windows: AtomicUsize,
}

/// Counts a connection for as long as it lives.
struct Counted<'a>(&'a Simulator, &'a AtomicUsize);

impl<'a> Counted<'a> {
    fn new(sim: &'a Simulator, count: &'a AtomicUsize) -> Self {
        count.fetch_add(1, Ordering::SeqCst);
        sim.tell_hosts();
        Self(sim, count)
    }
}

impl Drop for Counted<'_> {
    fn drop(&mut self) {
        let left = self.1.fetch_sub(1, Ordering::SeqCst) - 1;
        self.0.tell_hosts();
        if std::ptr::eq(self.1, &self.0.windows) && left == 0 {
            self.0.play(Device::release);
        }
    }
}

impl Default for Simulator {
    fn default() -> Self {
        Self {
            device: Mutex::default(),
            captions: Mutex::new(json!({})),
            to_hosts: broadcast::channel(1024).0,
            to_windows: broadcast::channel(4096).0,
            frame: watch::channel(Arc::default()).0,
            frames: AtomicU64::new(0),
            hosts: AtomicUsize::new(0),
            windows: AtomicUsize::new(0),
        }
    }
}

impl Simulator {
    pub fn new() -> Arc<Self> {
        Arc::default()
    }

    /// Serve the panel and the link until one of them fails.
    pub async fn serve(
        self: Arc<Self>,
        page: TcpListener,
        link: TcpListener,
    ) -> anyhow::Result<()> {
        let port = page.local_addr()?.port();
        let (a, b, c) = (self.clone(), self.clone(), self);
        tokio::select! {
            e = a.serve_page(page, port) => e,
            e = b.serve_link(link) => e,
            () = c.go_dark() => unreachable!("runs for ever"),
        }
    }

    /// Waits until there was a window and it has gone. Reloading the page doesn't count.
    pub async fn closed(&self) {
        let (mut seen, mut gone) = (false, 0);
        while gone < 6 {
            tokio::time::sleep(Duration::from_millis(500)).await;
            let open = self.windows.load(Ordering::SeqCst) > 0;
            seen |= open;
            gone = if seen && !open { gone + 1 } else { 0 };
        }
    }

    fn device(&self) -> MutexGuard<'_, Device> {
        self.device.lock().expect("device poisoned")
    }

    fn show(&self, message: Value) {
        let _ = self.to_windows.send(message.to_string());
    }

    fn log(&self, way: &str, port: Port, msg: &[u8]) {
        let hex: Vec<String> = msg.iter().map(|b| format!("{b:02X}")).collect();
        let port = if port == Port::Live { "Live" } else { "User" };
        self.show(json!({"t": "midi", "way": way, "port": port, "hex": hex.join(" ")}));
    }

    fn tell_hosts(&self) {
        self.show(json!({"t": "hosts", "n": self.hosts.load(Ordering::SeqCst)}));
    }

    /// Everything the panel shows now, as JSON. Also at `/state.json`.
    pub fn state(&self) -> Value {
        let mut state = self.device().snapshot();
        state["hosts"] = json!(self.hosts.load(Ordering::SeqCst));
        state["windows"] = json!(self.windows.load(Ordering::SeqCst));
        state["frames"] = json!(self.frames.load(Ordering::SeqCst));
        state["captions"] = self.captions.lock().expect("captions poisoned").clone();
        state
    }

    /// Let a hand do something, and send what the Push makes of it.
    fn play(&self, act: impl FnOnce(&mut Device) -> Vec<device::Sent>) {
        let mut d = self.device();
        let before = d.strip_lights();
        for (port, msg) in act(&mut d) {
            self.log("out", port, &msg);
            let _ = self.to_hosts.send((port, msg));
        }
        if d.strip_lights() != before {
            self.show(json!({"t": "strip", "v": d.strip_lights()}));
        }
    }

    /// Touch a control, as the window does.
    pub fn touch(&self, touch: Touch) {
        self.play(|d| d.touch(touch));
    }

    fn receive(&self, port: Port, msg: &[u8]) {
        let mut d = self.device();
        let answers = d.receive(port, msg);
        match msg {
            [0xF8] => self.show(json!({"t": "tick", "n": d.ticks})),
            // While a light changes, the page needs only that light.
            [0x80..=0x9F, n, _] if *n < 128 => {
                self.show(json!({"t": "note", "n": n, "v": d.pad_light(*n)}));
            }
            [0xB0..=0xBF, n, _] if *n > 1 && *n < 128 => {
                self.show(json!({"t": "cc", "n": n, "v": d.button_light(*n)}));
            }
            [0xF0, 0x00, 0x21, 0x1D, 0x01, 0x01, 0x03, ..] => {}
            _ => self.show(d.snapshot()),
        }
        if msg != [0xF8] {
            self.log("in", port, msg);
        }
        for (port, msg) in answers {
            self.log("out", port, &msg);
            let _ = self.to_hosts.send((port, msg));
        }
    }

    async fn go_dark(&self) {
        let mut seen = self.frame.subscribe();
        loop {
            if seen.borrow_and_update().is_empty() {
                let _ = seen.changed().await;
            } else if tokio::time::timeout(DARK_AFTER, seen.changed())
                .await
                .is_err()
            {
                self.frame.send_replace(Arc::default());
            }
        }
    }

    // --- The link: what a USB cable is to a real Push -------------------------
    async fn serve_link(self: Arc<Self>, listener: TcpListener) -> anyhow::Result<()> {
        loop {
            let (stream, _) = listener.accept().await?;
            let sim = self.clone();
            tokio::spawn(async move {
                let _counted = Counted::new(&sim, &sim.hosts);
                if let Err(e) = sim.link(stream).await {
                    eprintln!("push2-sim: a program was disconnected: {e}");
                }
            });
        }
    }

    async fn link(&self, stream: TcpStream) -> anyhow::Result<()> {
        stream.set_nodelay(true)?;
        let mut out = self.to_hosts.subscribe();
        let (mut read, mut write) = stream.into_split();
        let send = async {
            loop {
                match out.recv().await {
                    Ok((port, msg)) => {
                        let kind = if port == Port::Live {
                            wire::LIVE
                        } else {
                            wire::USER
                        };
                        let mut packet = vec![kind];
                        packet.extend((msg.len() as u32).to_be_bytes());
                        packet.extend(msg);
                        if write.write_all(&packet).await.is_err() {
                            return;
                        }
                    }
                    Err(broadcast::error::RecvError::Lagged(n)) => {
                        eprintln!("push2-sim: a program is too slow and missed {n} messages");
                    }
                    Err(broadcast::error::RecvError::Closed) => return,
                }
            }
        };
        let receive = async {
            loop {
                let Ok(kind) = read.read_u8().await else {
                    return anyhow::Ok(()); // it closed the connection
                };
                let size = read.read_u32().await? as usize;
                anyhow::ensure!(size <= FRAME_SIZE, "a packet of {size} bytes is too long");
                let mut body = vec![0; size];
                read.read_exact(&mut body).await?;
                match kind {
                    wire::LIVE => self.receive(Port::Live, &body),
                    wire::USER => self.receive(Port::User, &body),
                    wire::FRAME => {
                        let pixels = decode_frame(&body).map_err(anyhow::Error::msg)?;
                        self.frames.fetch_add(1, Ordering::SeqCst);
                        self.frame.send_replace(Arc::new(pixels));
                    }
                    wire::CAPTIONS => {
                        let words: Value = serde_json::from_slice(&body)?;
                        self.show(json!({"t": "captions", "v": words}));
                        *self.captions.lock().expect("captions poisoned") = words;
                    }
                    _ => anyhow::bail!("there is no packet kind {kind}"),
                }
            }
        };
        tokio::select! {
            () = send => Ok(()),
            done = receive => done,
        }
    }

    // --- The panel -------------------------------------------------------------
    async fn serve_page(self: Arc<Self>, listener: TcpListener, port: u16) -> anyhow::Result<()> {
        loop {
            let (stream, _) = listener.accept().await?;
            let sim = self.clone();
            tokio::spawn(async move {
                let _ = tokio::time::timeout(Duration::from_secs(5), request(&stream))
                    .await
                    .ok()
                    .flatten()
                    .map(|head| sim.answer(stream, head, port))?
                    .await;
                Some(())
            });
        }
    }

    async fn answer(
        self: Arc<Self>,
        mut stream: TcpStream,
        head: String,
        port: u16,
    ) -> anyhow::Result<()> {
        // Another web page in the same browser must not be able to play the Push.
        let ours = [format!("127.0.0.1:{port}"), format!("localhost:{port}")];
        let field = |name: &str| {
            head.lines().find_map(|l| {
                let (key, value) = l.split_once(':')?;
                key.eq_ignore_ascii_case(name).then(|| value.trim())
            })
        };
        let host_ok = field("host").is_some_and(|h| ours.iter().any(|o| o == h));
        let origin_ok =
            field("origin").is_none_or(|o| ours.iter().any(|ours| o == format!("http://{ours}")));
        let path = head.split(' ').nth(1).unwrap_or("/");
        let (status, kind, body) = if !host_ok || !origin_ok {
            ("403 Forbidden", "text/plain", "not from here".to_owned())
        } else if field("upgrade").is_some_and(|u| u.eq_ignore_ascii_case("websocket")) {
            return self.window(stream).await;
        } else {
            match path {
                "/" => ("200 OK", "text/html; charset=utf-8", PAGE.to_owned()),
                "/state.json" => ("200 OK", "application/json", self.state().to_string()),
                _ => ("404 Not Found", "text/plain", "not here".to_owned()),
            }
        };
        let mut request = vec![0; head.len()];
        stream.read_exact(&mut request).await?;
        let reply = format!(
            "HTTP/1.1 {status}\r\nContent-Type: {kind}\r\nContent-Length: {}\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n{body}",
            body.len()
        );
        stream.write_all(reply.as_bytes()).await?;
        stream.shutdown().await?;
        Ok(())
    }

    async fn window(&self, stream: TcpStream) -> anyhow::Result<()> {
        stream.set_nodelay(true)?;
        let (mut out, mut hands) = tokio_tungstenite::accept_async(stream).await?.split();
        let _counted = Counted::new(self, &self.windows);
        let mut news = self.to_windows.subscribe();
        let mut frame = self.frame.subscribe();
        frame.mark_changed();
        out.send(Message::text(self.state().to_string())).await?;
        loop {
            tokio::select! {
                hand = hands.next() => match hand {
                    Some(Ok(Message::Text(text))) => {
                        if let Some(touch) = parse_touch(&text) {
                            self.touch(touch);
                        }
                    }
                    Some(Ok(Message::Close(_)) | Err(_)) | None => return Ok(()),
                    Some(Ok(_)) => {}
                },
                got = news.recv() => match got {
                    Ok(text) => out.send(Message::text(text)).await?,
                    // It fell behind. Show it everything again.
                    Err(broadcast::error::RecvError::Lagged(_)) => {
                        news = self.to_windows.subscribe();
                        out.send(Message::text(self.state().to_string())).await?;
                    }
                    Err(broadcast::error::RecvError::Closed) => return Ok(()),
                },
                _ = frame.changed() => {
                    let pixels = frame.borrow_and_update().clone();
                    out.send(Message::Binary(tungstenite::Bytes::copy_from_slice(&pixels))).await?;
                }
            }
        }
    }
}

/// `{"k":"pad","n":36,"v":100}`: what the page sends for each touch.
fn parse_touch(text: &str) -> Option<Touch> {
    let v: Value = serde_json::from_str(text).ok()?;
    let n = || u8::try_from(v["n"].as_u64()?).ok();
    let value = || v["v"].as_i64();
    Some(match v["k"].as_str()? {
        "pad" => Touch::Pad(n()?, value()?.clamp(0, 127) as u8),
        "press" => Touch::Pressure(n()?, value()?.clamp(1, 127) as u8),
        "button" => Touch::Button(n()?, value()? > 0),
        "turn" => Touch::Turn(n()?, value()?.clamp(-64, 63) as i8),
        "touch" => Touch::Encoder(n()?, value()? > 0),
        "strip" => Touch::Strip(v["v"].as_f64().map(|x| x as f32)),
        _ => return None,
    })
}

/// The head of an HTTP request, left in the stream so a websocket can read it again.
async fn request(stream: &TcpStream) -> Option<String> {
    let mut buffer = vec![0; 16 * 1024];
    loop {
        let n = stream.peek(&mut buffer).await.ok()?;
        if n == 0 {
            return None;
        }
        if let Some(end) = buffer[..n].windows(4).position(|w| w == b"\r\n\r\n") {
            return String::from_utf8(buffer[..end + 4].to_vec()).ok();
        }
        if n == buffer.len() {
            return None;
        }
        tokio::time::sleep(Duration::from_millis(5)).await;
    }
}

/// Where the panel and the link listen: this PC only.
pub fn local(port: u16) -> SocketAddr {
    SocketAddr::new(IpAddr::V4(Ipv4Addr::LOCALHOST), port)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_a_frame_as_usb_sends_it() {
        let mut usb = HEADER.to_vec();
        for _ in 0..HEIGHT {
            // Red, green and blue, then black, and 128 bytes of filler.
            let mut line = vec![0; LINE];
            for (i, pixel) in [0x001Fu16, 0x07E0, 0xF800].iter().enumerate() {
                line[2 * i..2 * i + 2].copy_from_slice(&pixel.to_le_bytes());
            }
            usb.extend(line.iter().enumerate().map(|(i, b)| b ^ SHAPING[i % 4]));
        }
        let pixels = decode_frame(&usb).unwrap();
        assert_eq!(pixels.len(), WIDTH * HEIGHT * 2);
        assert_eq!(pixels[..8], [0x1F, 0, 0xE0, 0x07, 0, 0xF8, 0, 0]);
        assert_eq!(pixels[WIDTH * 2..][..2], [0x1F, 0]);
        usb[0] = 0;
        assert!(decode_frame(&usb).is_err());
        assert!(decode_frame(&usb[1..]).is_err());
    }

    #[test]
    fn reads_touches() {
        assert_eq!(
            parse_touch(r#"{"k":"pad","n":36,"v":300}"#),
            Some(Touch::Pad(36, 127))
        );
        assert_eq!(
            parse_touch(r#"{"k":"strip","v":null}"#),
            Some(Touch::Strip(None))
        );
        assert_eq!(
            parse_touch(r#"{"k":"turn","n":71,"v":-2}"#),
            Some(Touch::Turn(71, -2))
        );
        assert_eq!(parse_touch(r#"{"k":"pad","n":999,"v":1}"#), None);
        assert_eq!(parse_touch("nonsense"), None);
    }
}
