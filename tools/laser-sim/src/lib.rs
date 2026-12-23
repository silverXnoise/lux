//! A pretend Ether Dream laser controller.
//!
//! It announces itself on the network and accepts points over TCP exactly like
//! the hardware does, so Lux, its bridge and Libera run their real code paths.
//! Points "play" at the requested rate; the last few milliseconds are kept for
//! the browser preview and for tests.
//!
//! Protocol: <https://ether-dream.com/protocol.html>. Libera reads hardware
//! revision 0 as "virtual", with the software revision as an offset from the
//! usual TCP port, which lets several simulators share one machine.

use std::collections::VecDeque;
use std::io::{BufRead, BufReader, Read, Write};
use std::net::{Ipv4Addr, SocketAddr, TcpListener, TcpStream, UdpSocket};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

const BASE_PORT: u16 = 7765;
const DISCOVERY_PORT: u16 = 7654;
const BUFFER_POINTS: usize = 4000;
const MAX_RATE: u32 = 100_000;
/// Played points kept for viewing: 50 ms at 30,000 points a second.
const HISTORY: usize = 1500;

const IDLE: u8 = 0;
const PREPARED: u8 = 1;
const PLAYING: u8 = 2;

/// One played point: position -1 to 1, colours 0 to 1.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Point {
    pub x: f32,
    pub y: f32,
    pub r: f32,
    pub g: f32,
    pub b: f32,
    /// The point rate changes here.
    new_rate: bool,
}

impl Point {
    pub fn is_lit(&self) -> bool {
        self.r > 0.0 || self.g > 0.0 || self.b > 0.0
    }
}

struct Playback {
    state: u8,
    underflow: bool,
    queue: VecDeque<Point>,
    played: VecDeque<Point>,
    played_total: u32,
    rate: u32,
    next_rates: VecDeque<u32>,
    clock: Instant,
}

impl Playback {
    fn new() -> Self {
        Self {
            state: IDLE,
            underflow: false,
            queue: VecDeque::new(),
            played: VecDeque::new(),
            played_total: 0,
            rate: 0,
            next_rates: VecDeque::new(),
            clock: Instant::now(),
        }
    }

    /// Play whatever is due by now. Running dry stops playback, as on hardware.
    fn advance(&mut self) {
        while self.state == PLAYING {
            let step = Duration::from_secs_f64(1.0 / f64::from(self.rate.max(1)));
            if self.clock.elapsed() < step {
                return;
            }
            self.clock += step;
            let Some(p) = self.queue.pop_front() else {
                self.state = IDLE;
                self.underflow = true;
                self.played.clear();
                return;
            };
            if p.new_rate {
                self.rate = self.next_rates.pop_front().unwrap_or(self.rate);
            }
            self.played_total = self.played_total.wrapping_add(1);
            if self.played.len() == HISTORY {
                self.played.pop_front();
            }
            self.played.push_back(p);
        }
    }

    fn stop(&mut self) {
        self.state = IDLE;
        self.queue.clear();
        self.played.clear();
        self.next_rates.clear();
    }

    fn status(&self) -> [u8; 20] {
        let mut s = [0; 20];
        s[2] = self.state;
        s[6..8].copy_from_slice(&(u16::from(self.underflow) << 1).to_le_bytes());
        s[10..12].copy_from_slice(&(self.queue.len() as u16).to_le_bytes());
        s[12..16].copy_from_slice(&self.rate.to_le_bytes());
        s[16..20].copy_from_slice(&self.played_total.to_le_bytes());
        s
    }
}

fn u16_at(b: &[u8], i: usize) -> u16 {
    u16::from_le_bytes([b[i], b[i + 1]])
}

fn u32_at(b: &[u8], i: usize) -> u32 {
    u32::from_le_bytes([b[i], b[i + 1], b[i + 2], b[i + 3]])
}

fn decode_point(b: &[u8]) -> Point {
    let position = |i| f32::from(u16_at(b, i) as i16) / 32767.0;
    let level = |i| f32::from(u16_at(b, i)) / 65535.0;
    Point {
        new_rate: u16_at(b, 0) & 0x8000 != 0,
        x: position(2),
        y: position(4),
        r: level(6),
        g: level(8),
        b: level(10),
    }
}

/// A running simulator. Stops when dropped.
pub struct Simulator {
    playback: Arc<Mutex<Playback>>,
    stop: Arc<AtomicBool>,
    number: u8,
}

impl Simulator {
    /// Start simulator `number`, announcing to `announce`. Number 0 poses as
    /// real hardware, for software that skips virtual controllers.
    pub fn start(number: u8, announce: Ipv4Addr) -> anyhow::Result<Self> {
        let offset = u16::from(number);
        // Only reachable from this machine unless it is announced wider.
        let listen = if announce.is_loopback() {
            Ipv4Addr::LOCALHOST
        } else {
            Ipv4Addr::UNSPECIFIED
        };
        let listener = TcpListener::bind((listen, BASE_PORT + offset))?;
        listener.set_nonblocking(true)?;
        let udp = UdpSocket::bind((listen, 0))?;
        udp.set_broadcast(true)?;

        let sim = Self {
            playback: Arc::new(Mutex::new(Playback::new())),
            stop: Arc::default(),
            number,
        };
        let (playback, stop) = (sim.playback.clone(), sim.stop.clone());
        std::thread::spawn(move || {
            while !stop.load(Ordering::Relaxed) {
                match listener.accept() {
                    Ok((stream, _)) => {
                        let _ = serve(stream, &playback, &stop);
                        lock(&playback).stop();
                    }
                    Err(_) => std::thread::sleep(Duration::from_millis(20)),
                }
            }
        });
        let (playback, stop) = (sim.playback.clone(), sim.stop.clone());
        std::thread::spawn(move || {
            while !stop.load(Ordering::Relaxed) {
                let mut hello = vec![0x02, b'L', b'U', b'X', 0, number]; // MAC address
                let hardware = if number == 0 { 2u16 } else { 0 }; // 0 is virtual
                hello.extend(hardware.to_le_bytes());
                hello.extend(offset.to_le_bytes());
                hello.extend((BUFFER_POINTS as u16).to_le_bytes());
                hello.extend(MAX_RATE.to_le_bytes());
                hello.extend(lock(&playback).status());
                let _ = udp.send_to(&hello, (announce, DISCOVERY_PORT));
                std::thread::sleep(Duration::from_millis(500));
            }
        });
        Ok(sim)
    }

    /// The id Libera gives this simulator.
    pub fn id(&self) -> String {
        format!("024C555800{:02X}", self.number)
    }

    /// The most recently played points, oldest first. Empty when stopped.
    pub fn picture(&self) -> Vec<Point> {
        let mut p = lock(&self.playback);
        p.advance();
        p.played.iter().copied().collect()
    }

    pub fn is_lit(&self) -> bool {
        self.picture().iter().any(Point::is_lit)
    }

    /// Points a second while playing, otherwise 0.
    pub fn rate(&self) -> u32 {
        let mut p = lock(&self.playback);
        p.advance();
        if p.state == PLAYING { p.rate } else { 0 }
    }

    /// Serve the browser preview until the process ends.
    pub fn serve_preview(&self, listener: TcpListener) -> anyhow::Result<()> {
        for stream in listener.incoming() {
            let _ = self.answer(stream?);
        }
        Ok(())
    }

    fn answer(&self, mut stream: TcpStream) -> std::io::Result<()> {
        stream.set_read_timeout(Some(Duration::from_secs(1)))?;
        let mut line = String::new();
        let mut reader = BufReader::new(stream.try_clone()?);
        reader.read_line(&mut line)?;
        let mut header = String::new();
        while reader.read_line(&mut header)? > 2 {
            header.clear();
        }
        let (kind, body) = match line.split(' ').nth(1) {
            Some("/picture") => ("application/json", self.picture_json()),
            Some("/") => (
                "text/html; charset=utf-8",
                include_str!("preview.html").to_owned(),
            ),
            _ => {
                return stream.write_all(
                    b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n",
                );
            }
        };
        write!(
            stream,
            "HTTP/1.1 200 OK\r\nContent-Type: {kind}\r\nContent-Length: {}\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n{body}",
            body.len()
        )
    }

    fn picture_json(&self) -> String {
        let points: Vec<String> = self
            .picture()
            .iter()
            .map(|p| format!("[{:.4},{:.4},{:.3},{:.3},{:.3}]", p.x, p.y, p.r, p.g, p.b))
            .collect();
        format!(
            r#"{{"rate":{},"points":[{}]}}"#,
            self.rate(),
            points.join(",")
        )
    }
}

impl Drop for Simulator {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
    }
}

fn lock(p: &Mutex<Playback>) -> std::sync::MutexGuard<'_, Playback> {
    p.lock().expect("poisoned")
}

/// Fill `buf`, giving up when the simulator stops.
fn read_exact(stream: &mut TcpStream, buf: &mut [u8], stop: &AtomicBool) -> std::io::Result<()> {
    use std::io::ErrorKind::{Interrupted, TimedOut, UnexpectedEof, WouldBlock};
    let mut done = 0;
    while done < buf.len() {
        if stop.load(Ordering::Relaxed) {
            return Err(UnexpectedEof.into());
        }
        match stream.read(&mut buf[done..]) {
            Ok(0) => return Err(UnexpectedEof.into()),
            Ok(n) => done += n,
            Err(e) if matches!(e.kind(), WouldBlock | TimedOut | Interrupted) => {}
            Err(e) => return Err(e),
        }
    }
    Ok(())
}

fn serve(
    mut stream: TcpStream,
    playback: &Mutex<Playback>,
    stop: &AtomicBool,
) -> std::io::Result<()> {
    stream.set_nonblocking(false)?;
    stream.set_nodelay(true)?;
    stream.set_read_timeout(Some(Duration::from_millis(100)))?;
    let reply = |stream: &mut TcpStream, code: u8, command: u8, p: &Playback| {
        let mut r = vec![code, command];
        r.extend(p.status());
        stream.write_all(&r)
    };
    reply(&mut stream, b'a', b'?', &lock(playback))?;
    loop {
        let mut command = [0];
        read_exact(&mut stream, &mut command, stop)?;
        let command = command[0];
        let mut body = vec![
            0;
            match command {
                b'b' => 6,
                b'q' => 4,
                b'd' => 2,
                _ => 0,
            }
        ];
        read_exact(&mut stream, &mut body, stop)?;
        if command == b'd' {
            let count = usize::from(u16_at(&body, 0));
            body = vec![0; count * 18];
            read_exact(&mut stream, &mut body, stop)?;
        }
        if command == b'v' {
            let mut version = [0; 32];
            version[..7].copy_from_slice(b"lux-sim");
            stream.write_all(&version)?;
            continue;
        }
        let mut p = lock(playback);
        p.advance();
        let mut code = b'a';
        match command {
            b'?' => {}
            b'p' if p.state == IDLE => {
                p.stop();
                p.state = PREPARED;
                p.underflow = false;
            }
            b'b' if p.state == PREPARED => {
                p.rate = u32_at(&body, 2).min(MAX_RATE);
                p.state = PLAYING;
                p.clock = Instant::now();
            }
            b'q' if p.state != IDLE => p.next_rates.push_back(u32_at(&body, 0).min(MAX_RATE)),
            b'd' if p.state != IDLE => {
                if p.queue.len() + body.len() / 18 > BUFFER_POINTS {
                    code = b'F';
                } else {
                    p.queue.extend(body.chunks_exact(18).map(decode_point));
                }
            }
            b's' if p.state != IDLE => p.stop(),
            b'c' => p.stop(),
            0 | 0xff => p.stop(),
            _ => code = b'I',
        }
        reply(&mut stream, code, command, &p)?;
    }
}

/// Address for the preview page.
pub fn preview_address(port: u16) -> SocketAddr {
    (Ipv4Addr::LOCALHOST, port).into()
}
