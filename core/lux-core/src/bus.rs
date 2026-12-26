//! In-process event bus (ADR 0002).
//!
//! Every message is an [`Event`] with an OSC-style address. Subscribers
//! register OSC address patterns and read from their own bounded queue.
//! Publishing never blocks or awaits: if a subscriber's queue is full, its
//! oldest event is dropped and counted, so one stuck adapter can't stall the
//! clock or other adapters.

use std::collections::VecDeque;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex, RwLock};
use std::time::{Duration, Instant};

use regex::Regex;
use tokio::sync::Notify;

use crate::value::Value;

#[derive(Clone, Debug)]
pub struct Event {
    pub address: String,
    pub args: Vec<Value>,
    /// When this event was created.
    pub ts: Instant,
    /// When the input that caused this event was created, for end-to-end latency.
    pub origin: Option<Instant>,
    pub source: String,
}

impl Event {
    pub fn new(address: impl Into<String>, args: Vec<Value>) -> Self {
        Self {
            address: address.into(),
            args,
            ts: Instant::now(),
            origin: None,
            source: String::new(),
        }
    }

    pub fn with_source(mut self, source: impl Into<String>) -> Self {
        self.source = source.into();
        self
    }

    pub fn with_origin(mut self, origin: Instant) -> Self {
        self.origin = Some(origin);
        self
    }

    pub fn at(mut self, ts: Instant) -> Self {
        self.ts = ts;
        self
    }

    /// The instant latency is measured from: the origin if set, else this event's own time.
    pub fn origin_or_ts(&self) -> Instant {
        self.origin.unwrap_or(self.ts)
    }

    /// Time from the originating input until now, if an origin is set.
    pub fn latency(&self) -> Option<Duration> {
        self.origin.map(|o| o.elapsed())
    }

    pub fn parts(&self) -> impl Iterator<Item = &str> {
        self.address.trim_matches('/').split('/')
    }

    pub fn last_part(&self) -> &str {
        self.address.rsplit('/').next().unwrap_or("")
    }

    pub fn arg_f64(&self, i: usize) -> Option<f64> {
        self.args.get(i).and_then(Value::as_f64)
    }
}

#[derive(Debug, thiserror::Error)]
#[error("bad address pattern {pattern:?}: {reason}")]
pub struct PatternError {
    pub pattern: String,
    pub reason: String,
}

/// Compile an OSC 1.0 address pattern.
///
/// Supports `*` and `?` (within one path segment), `[abc]`, `[a-z]`, `[!abc]`
/// and `{foo,bar}`. As a Lux extension, a trailing `/...` matches the prefix
/// and any number of further segments, e.g. `/midi/...`.
pub fn compile_pattern(pattern: &str) -> Result<Regex, PatternError> {
    let err = |reason: &str| PatternError {
        pattern: pattern.to_owned(),
        reason: reason.to_owned(),
    };
    let (body, tail) = match pattern.strip_suffix("/...") {
        Some(b) => (b, "(?:/.*)?"),
        None => (pattern, ""),
    };
    let chars: Vec<char> = body.chars().collect();
    let mut re = String::from("^");
    let mut i = 0;
    while i < chars.len() {
        match chars[i] {
            '*' => re.push_str("[^/]*"),
            '?' => re.push_str("[^/]"),
            '[' => {
                let end = chars[i..]
                    .iter()
                    .position(|&c| c == ']')
                    .ok_or_else(|| err("unclosed ["))?
                    + i;
                let mut set: String = chars[i + 1..end].iter().collect();
                if let Some(rest) = set.strip_prefix('!') {
                    set = format!("^{rest}");
                }
                re.push('[');
                re.push_str(&set.replace('\\', "\\\\"));
                re.push(']');
                i = end;
            }
            '{' => {
                let end = chars[i..]
                    .iter()
                    .position(|&c| c == '}')
                    .ok_or_else(|| err("unclosed {"))?
                    + i;
                let alts: String = chars[i + 1..end].iter().collect();
                let alts: Vec<String> = alts.split(',').map(regex::escape).collect();
                re.push_str(&format!("(?:{})", alts.join("|")));
                i = end;
            }
            c => re.push_str(&regex::escape(&c.to_string())),
        }
        i += 1;
    }
    re.push_str(tail);
    re.push('$');
    Regex::new(&re).map_err(|e| err(&e.to_string()))
}

struct SubInner {
    id: u64,
    name: String,
    pattern: Regex,
    capacity: usize,
    queue: Mutex<VecDeque<Event>>,
    notify: Notify,
    dropped: AtomicU64,
}

impl SubInner {
    fn offer(&self, ev: Event) {
        let mut q = self.queue.lock().expect("bus queue poisoned");
        if q.len() >= self.capacity {
            q.pop_front();
            self.dropped.fetch_add(1, Ordering::Relaxed);
        }
        q.push_back(ev);
        drop(q);
        self.notify.notify_one();
    }
}

#[derive(Default)]
struct BusInner {
    subs: RwLock<Vec<Arc<SubInner>>>,
    next_id: AtomicU64,
    published: AtomicU64,
}

/// Cheap to clone; all clones share the same subscribers.
#[derive(Clone, Default)]
pub struct Bus {
    inner: Arc<BusInner>,
}

/// Per-subscriber counters, as reported by [`Bus::stats`].
#[derive(Clone, Debug, PartialEq)]
pub struct SubStats {
    pub name: String,
    pub queued: usize,
    pub dropped: u64,
}

impl Bus {
    pub fn new() -> Self {
        Self::default()
    }

    /// Subscribe with a queue of `capacity` events. Unsubscribes when dropped.
    pub fn subscribe(
        &self,
        pattern: &str,
        capacity: usize,
        name: impl Into<String>,
    ) -> Result<Subscription, PatternError> {
        let name = name.into();
        let inner = Arc::new(SubInner {
            id: self.inner.next_id.fetch_add(1, Ordering::Relaxed),
            name: if name.is_empty() {
                pattern.to_owned()
            } else {
                name
            },
            pattern: compile_pattern(pattern)?,
            capacity: capacity.max(1),
            queue: Mutex::new(VecDeque::with_capacity(capacity.min(1024))),
            notify: Notify::new(),
            dropped: AtomicU64::new(0),
        });
        self.inner
            .subs
            .write()
            .expect("bus poisoned")
            .push(inner.clone());
        Ok(Subscription {
            bus: self.clone(),
            inner,
        })
    }

    /// Deliver `ev` to every matching subscriber. Returns how many matched.
    pub fn publish(&self, ev: Event) -> usize {
        self.inner.published.fetch_add(1, Ordering::Relaxed);
        let subs = self.inner.subs.read().expect("bus poisoned");
        let matching: Vec<&Arc<SubInner>> = subs
            .iter()
            .filter(|s| s.pattern.is_match(&ev.address))
            .collect();
        let n = matching.len();
        if let Some((last, rest)) = matching.split_last() {
            for s in rest {
                s.offer(ev.clone());
            }
            last.offer(ev);
        }
        n
    }

    /// Shorthand for `publish(Event::new(address, args))`.
    pub fn emit(&self, address: &str, args: Vec<Value>) -> usize {
        self.publish(Event::new(address, args))
    }

    pub fn published(&self) -> u64 {
        self.inner.published.load(Ordering::Relaxed)
    }

    pub fn stats(&self) -> Vec<SubStats> {
        self.inner
            .subs
            .read()
            .expect("bus poisoned")
            .iter()
            .map(|s| SubStats {
                name: s.name.clone(),
                queued: s.queue.lock().map(|q| q.len()).unwrap_or(0),
                dropped: s.dropped.load(Ordering::Relaxed),
            })
            .collect()
    }

    fn remove(&self, id: u64) {
        if let Ok(mut subs) = self.inner.subs.write() {
            subs.retain(|s| s.id != id);
        }
    }
}

pub struct Subscription {
    bus: Bus,
    inner: Arc<SubInner>,
}

impl Subscription {
    /// Wait for the next event.
    pub async fn recv(&self) -> Event {
        loop {
            if let Some(ev) = self.try_recv() {
                return ev;
            }
            self.inner.notify.notified().await;
        }
    }

    pub fn try_recv(&self) -> Option<Event> {
        self.inner
            .queue
            .lock()
            .expect("bus queue poisoned")
            .pop_front()
    }

    pub fn len(&self) -> usize {
        self.inner.queue.lock().map(|q| q.len()).unwrap_or(0)
    }

    pub fn is_empty(&self) -> bool {
        self.len() == 0
    }

    pub fn dropped(&self) -> u64 {
        self.inner.dropped.load(Ordering::Relaxed)
    }

    pub fn name(&self) -> &str {
        &self.inner.name
    }

    /// Drop queued events created more than `age` ago. For outputs that were down
    /// for a while and shouldn't replay everything they missed.
    pub fn discard_older_than(&self, age: Duration) {
        self.inner
            .queue
            .lock()
            .expect("bus queue poisoned")
            .retain(|ev| ev.ts.elapsed() <= age);
    }

    /// Take everything currently queued.
    pub fn drain(&self) -> Vec<Event> {
        self.inner
            .queue
            .lock()
            .expect("bus queue poisoned")
            .drain(..)
            .collect()
    }
}

impl Drop for Subscription {
    fn drop(&mut self) {
        self.bus.remove(self.inner.id);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn m(p: &str, a: &str) -> bool {
        compile_pattern(p).unwrap().is_match(a)
    }

    #[test]
    fn patterns() {
        let a = "/midi/in/pads/note/36";
        assert!(m("/midi/in/pads/note/36", a));
        assert!(m("/midi/in/*/note/*", a));
        assert!(!m("/midi/in/*/note", a));
        assert!(m("/midi/in/pads/note/3?", a));
        assert!(m("/midi/in/pads/note/[0-3]6", a));
        assert!(!m("/midi/in/pads/note/[!3]6", a));
        assert!(m("/clock/{tick,beat}", "/clock/beat"));
        assert!(!m("/clock/{tick,beat}", "/clock/bar"));
        assert!(m("/midi/...", a));
        assert!(m("/midi/...", "/midi"));
        assert!(!m("/midi/...", "/midifoo"));
        assert!(!m("/a.b", "/aXb")); // regex metacharacters are escaped
        assert!(compile_pattern("/x/[ab").is_err());
    }

    #[tokio::test]
    async fn routes_to_matching_subscribers() {
        let bus = Bus::new();
        let notes = bus.subscribe("/midi/in/*/note/*", 16, "").unwrap();
        let all = bus.subscribe("/...", 16, "all").unwrap();
        let ev = Event::new("/midi/in/pads/note/36", vec![100.into()]).with_source("test");
        assert_eq!(bus.publish(ev), 2);
        assert_eq!(bus.emit("/clock/tick", vec![0.into()]), 1);
        let got = notes.recv().await;
        assert_eq!(got.args, vec![Value::Int(100)]);
        assert_eq!(got.source, "test");
        assert_eq!(got.last_part(), "36");
        assert_eq!(all.len(), 2);
    }

    #[test]
    fn full_queue_drops_oldest() {
        let bus = Bus::new();
        let slow = bus.subscribe("/x", 2, "slow").unwrap();
        for i in 0..5 {
            bus.emit("/x", vec![i.into()]);
        }
        assert_eq!(slow.dropped(), 3);
        let left: Vec<_> = slow
            .drain()
            .into_iter()
            .map(|e| e.args[0].clone())
            .collect();
        assert_eq!(left, vec![Value::Int(3), Value::Int(4)]);
        assert_eq!(bus.stats()[0].dropped, 3);
    }

    #[test]
    fn drop_unsubscribes() {
        let bus = Bus::new();
        let sub = bus.subscribe("/x", 4, "").unwrap();
        drop(sub);
        assert_eq!(bus.emit("/x", vec![]), 0);
    }

    #[tokio::test]
    async fn recv_wakes_on_publish() {
        let bus = Bus::new();
        let sub = bus.subscribe("/x", 4, "").unwrap();
        let b2 = bus.clone();
        tokio::spawn(async move {
            tokio::time::sleep(Duration::from_millis(5)).await;
            b2.emit("/x", vec![1.into()]);
        });
        let ev = tokio::time::timeout(Duration::from_secs(1), sub.recv())
            .await
            .unwrap();
        assert_eq!(ev.address, "/x");
    }
}
