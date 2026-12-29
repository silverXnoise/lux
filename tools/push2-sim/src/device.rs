//! What a Push 2 does with MIDI: its lights, its settings and its answers.
//!
//! Follows Ableton's "Push 2 MIDI and Display Interface Manual", revision 1.1.
//! Nothing in here knows about windows or networks.

use std::time::Instant;

use serde_json::{Value, json};

/// The two MIDI ports of a Push 2. Which one is active depends on [`Mode`].
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Port {
    Live,
    User,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mode {
    Live,
    User,
    Dual,
}

impl Mode {
    fn uses(self, port: Port) -> bool {
        matches!(
            (self, port),
            (Mode::Dual, _) | (Mode::Live, Port::Live) | (Mode::User, Port::User)
        )
    }
}

/// A message the Push sends, and the port it leaves by.
pub type Sent = (Port, Vec<u8>);

pub const USER_BUTTON: u8 = 59;
pub const STRIP_NOTE: u8 = 12;
const SYSEX: [u8; 6] = [0xF0, 0x00, 0x21, 0x1D, 0x01, 0x01];
const STRIP_LEDS: usize = 31;
/// Brightness of the touch strip's eight levels.
const STRIP_PALETTE: [u8; 8] = [0, 2, 4, 8, 16, 32, 64, 127];

/// One light: it moves from one palette colour to another, as its MIDI channel says.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Led {
    pub from: u8,
    pub to: u8,
    pub channel: u8,
}

impl Led {
    fn set(&mut self, colour: u8, channel: u8) {
        *self = if channel == 0 {
            Led {
                from: colour,
                to: colour,
                channel,
            }
        } else {
            // A finished one-shot has become its target colour.
            let from = if (1..=5).contains(&self.channel) {
                self.to
            } else {
                self.from
            };
            Led {
                from,
                to: colour,
                channel,
            }
        };
    }
}

/// What a hand does to the controls.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Touch {
    /// A pad, by note. Velocity 0 lets go.
    Pad(u8, u8),
    /// How hard a held pad is pressed.
    Pressure(u8, u8),
    /// A button, by controller number.
    Button(u8, bool),
    /// An encoder, by controller number, in steps.
    Turn(u8, i8),
    /// A finger on an encoder, by its touch note.
    Encoder(u8, bool),
    /// The touch strip, 0 at the bottom to 1 at the top. `None` lets go.
    Strip(Option<f32>),
}

pub struct Device {
    pub notes: [Led; 128],
    pub ccs: [Led; 128],
    /// Red, green, blue and white for every colour number.
    pub palette: [[u8; 4]; 128],
    applied: [[u8; 4]; 128],
    pub brightness: u8,
    pub display_brightness: u8,
    pub mode: Mode,
    strip_config: u8,
    strip_leds: [u8; STRIP_LEDS],
    strip_value: u8,
    strip_held: bool,
    poly_pressure: bool,
    balance: [u16; 11],
    curve: [u8; 128],
    pad_settings: [u8; 64],
    pads: [u8; 128],
    pressure: u8,
    buttons: [bool; 128],
    encoders: [bool; 128],
    run_id: u8,
    started: Instant,
    /// MIDI clock messages since the last start: the phase of blinking lights.
    pub ticks: u64,
}

impl Default for Device {
    fn default() -> Self {
        let palette = default_palette();
        Self {
            notes: [Led::default(); 128],
            ccs: [Led::default(); 128],
            palette,
            applied: palette,
            brightness: 127,
            display_brightness: 255,
            mode: Mode::Live,
            strip_config: 0x68,
            strip_leds: [0; STRIP_LEDS],
            strip_value: 128,
            strip_held: false,
            poly_pressure: false,
            balance: [1024; 11],
            curve: std::array::from_fn(|i| (i as u8).max(1)),
            pad_settings: [0; 64],
            pads: [0; 128],
            pressure: 0,
            buttons: [false; 128],
            encoders: [false; 128],
            run_id: 0,
            started: Instant::now(),
            ticks: 0,
        }
    }
}

/// The colours Ableton documents are exact. The manual leaves the others out, so
/// those are a rainbow: set your own with the palette command if they matter.
fn default_palette() -> [[u8; 4]; 128] {
    let mut out = [[0; 4]; 128];
    for (i, c) in out.iter_mut().enumerate() {
        let [r, g, b] = match i {
            0 => [0; 3],
            122 => [204; 3],
            123 => [64; 3],
            124 => [20; 3],
            125 => [0, 0, 255],
            126 => [0, 255, 0],
            127 => [255, 0, 0],
            _ => {
                let hue = (i - 1) as f32 / 121.0 * 6.0;
                std::array::from_fn(|k| {
                    let away = (hue - [0.0, 2.0, 4.0][k]).rem_euclid(6.0);
                    let near = away.min(6.0 - away);
                    ((2.0 - near).clamp(0.0, 1.0) * 255.0) as u8
                })
            }
        };
        let white = match i {
            0..=16 => i * 2,
            17..=48 => 32 + (i - 16) * 52 / 32,
            _ => 84 + (i - 48) * 44 / 79,
        };
        *c = [r, g, b, white as u8];
    }
    out
}

/// A Push has a coloured light behind every pad and behind these buttons. The rest are white.
pub fn is_rgb(cc: u8) -> bool {
    matches!(cc, 20..=27 | 29 | 36..=43 | 60 | 61 | 85 | 86 | 89 | 102..=109)
}

impl Device {
    // --- From the computer --------------------------------------------------
    /// One whole MIDI message from the computer. Returns the Push's answers.
    pub fn receive(&mut self, port: Port, msg: &[u8]) -> Vec<Sent> {
        match msg {
            [0xF0, .., 0xF7] => return self.sysex(port, msg),
            // The User button's light listens to both ports.
            [0xB0, USER_BUTTON, v] if *v < 128 => self.ccs[USER_BUTTON as usize].set(*v, 0),
            _ if !self.mode.uses(port) => {}
            [0xF8] => self.ticks += 1,
            [0xFA | 0xFB] => self.ticks = 0,
            [status, n, v] if *n < 128 && *v < 128 => {
                let channel = status & 0x0F;
                match status & 0xF0 {
                    0x90 if (36..=99).contains(n) => self.notes[*n as usize].set(*v, channel),
                    0x80 if (36..=99).contains(n) => self.notes[*n as usize].set(0, 0),
                    0xB0 if *n == 1 && self.strip_config & 0b111 == 0b101 => {
                        self.strip_value = v << 1 | v >> 6;
                    }
                    0xB0 => self.ccs[*n as usize].set(*v, channel),
                    0xE0 if self.strip_config & 0b111 == 0b001 => {
                        self.strip_value = v << 1 | n >> 6;
                    }
                    _ => {}
                }
            }
            _ => {}
        }
        Vec::new()
    }

    fn sysex(&mut self, port: Port, msg: &[u8]) -> Vec<Sent> {
        if matches!(msg, [0xF0, 0x7E, 0x01 | 0x7F, 0x06, 0x01, 0xF7]) {
            // Version 1.0, build 60, and serial number 0, so it can't pass for a real one.
            return vec![(
                port,
                vec![
                    0xF0, 0x7E, 0x01, 0x06, 0x02, 0x00, 0x21, 0x1D, 0x67, 0x32, 0x02, 0x00, 0x01,
                    0x00, 60, 0, 0, 0, 0, 0, 0, 0x01, 0xF7,
                ],
            )];
        }
        let Some([id, args @ ..]) = msg
            .strip_prefix(&SYSEX)
            .and_then(|m| m.strip_suffix(&[0xF7]))
        else {
            return Vec::new();
        };
        if args.iter().any(|v| *v > 127) {
            return Vec::new();
        }
        let answer = |args: &[u8]| {
            let mut m = SYSEX.to_vec();
            m.push(*id);
            m.extend_from_slice(args);
            m.push(0xF7);
            m
        };
        let reply = |args: &[u8]| vec![(port, answer(args))];
        match (*id, args) {
            (0x03, [i, rest @ ..]) if rest.len() == 8 => {
                self.palette[*i as usize] =
                    std::array::from_fn(|k| rest[2 * k] | (rest[2 * k + 1] & 1) << 7);
            }
            (0x04, [i]) => {
                let mut out = vec![*i];
                for v in self.palette[*i as usize] {
                    out.extend([v & 127, v >> 7]);
                }
                return reply(&out);
            }
            (0x05, []) => self.applied = self.palette,
            (0x06, [b]) => self.brightness = *b,
            (0x07, []) => return reply(&[self.brightness]),
            (0x08, [lo, hi]) => self.display_brightness = lo | (hi & 1) << 7,
            (0x09, []) => {
                return reply(&[self.display_brightness & 127, self.display_brightness >> 7]);
            }
            (0x0A, [m @ 0..=2]) => {
                self.mode = [Mode::Live, Mode::User, Mode::Dual][*m as usize];
                return [Port::Live, Port::User]
                    .map(|p| (p, answer(&[*m])))
                    .to_vec();
            }
            (0x14, [c @ 0..=10, lo, hi]) => {
                self.balance[*c as usize] = u16::from(*lo) | u16::from(*hi) << 7;
            }
            (0x15, [c @ 0..=10]) => {
                let b = self.balance[*c as usize];
                return reply(&[*c, (b & 127) as u8, (b >> 7) as u8]);
            }
            (0x17, [flags]) => self.strip_config = *flags,
            (0x18, []) => return reply(&[self.strip_config]),
            (0x19, rows) if rows.len() == 16 && self.strip_config & 0b11 == 0b11 => {
                for (i, led) in self.strip_leds.iter_mut().enumerate() {
                    *led = rows[i / 2] >> (3 * (i % 2)) & 7;
                }
            }
            (0x1A, args) if args.len() <= 1 => {
                if let Some(run @ 1..) = args.first() {
                    self.run_id = *run;
                }
                let up = self.started.elapsed().as_secs() as u32;
                let mut out = vec![1, self.run_id];
                out.extend((0..5).map(|k| (up >> (7 * k) & 127) as u8));
                return reply(&out);
            }
            (0x1D, [scene @ 1..=8]) => {
                let mut out = vec![*scene];
                out.extend([(1690 & 127) as u8, (1690 >> 7) as u8].repeat(8));
                return reply(&out);
            }
            (0x1E, [m @ 0..=1]) => self.poly_pressure = *m == 1,
            (0x1F, []) => return reply(&[u8::from(self.poly_pressure)]),
            (0x20, [start, values @ ..]) if start % 16 == 0 && values.len() == 16 => {
                let at = *start as usize;
                self.curve[at..at + 16].copy_from_slice(values);
            }
            (0x21, [i]) => return reply(&[*i, self.curve[*i as usize]]),
            (0x23, [c @ 0..=10, _, _]) => return reply(&[*c, 0]),
            (0x28, [0, 0, s @ 0..=2]) => self.pad_settings = [*s; 64],
            (0x28, [scene @ 1..=8, track @ 1..=8, s @ 0..=2]) => {
                self.pad_settings[(scene - 1) as usize * 8 + (track - 1) as usize] = *s;
            }
            (0x29, [scene @ 1..=8, track @ 1..=8]) => {
                let s = self.pad_settings[(scene - 1) as usize * 8 + (track - 1) as usize];
                return reply(&[*scene, *track, s]);
            }
            _ => {}
        }
        Vec::new()
    }

    // --- From the hand -------------------------------------------------------
    fn send(&self, msg: Vec<u8>) -> Vec<Sent> {
        let both = msg[..2] == [0xB0, USER_BUTTON];
        [Port::Live, Port::User]
            .into_iter()
            .filter(|p| both || self.mode.uses(*p))
            .map(|p| (p, msg.clone()))
            .collect()
    }

    /// Something on the panel was touched. Returns the MIDI that the Push sends.
    pub fn touch(&mut self, touch: Touch) -> Vec<Sent> {
        let on = |yes: bool| if yes { 127 } else { 0 };
        match touch {
            Touch::Pad(n @ 36..=99, v) => {
                let v = v.min(127);
                let was = std::mem::replace(&mut self.pads[n as usize], v);
                match (was, v) {
                    (0, 0) => Vec::new(),
                    (_, 0) => {
                        let mut out = self.pressure_changed();
                        out.extend(self.send(vec![0x80, n, 0]));
                        out
                    }
                    (0, _) => self.send(vec![0x90, n, v]),
                    _ => Vec::new(),
                }
            }
            Touch::Pressure(n @ 36..=99, v) if self.pads[n as usize] > 0 => {
                let v = v.clamp(1, 127);
                if std::mem::replace(&mut self.pads[n as usize], v) == v {
                    Vec::new()
                } else if self.poly_pressure {
                    self.send(vec![0xA0, n, v])
                } else {
                    self.pressure_changed()
                }
            }
            Touch::Button(n @ 0..=127, down) if self.buttons[n as usize] != down => {
                self.buttons[n as usize] = down;
                self.send(vec![0xB0, n, on(down)])
            }
            Touch::Turn(n @ 0..=127, steps) if steps != 0 => {
                self.send(vec![0xB0, n, steps.clamp(-64, 63) as u8 & 127])
            }
            Touch::Encoder(n @ 0..=10, down) if self.encoders[n as usize] != down => {
                self.encoders[n as usize] = down;
                self.send(vec![0x90, n, on(down)])
            }
            Touch::Strip(at) => self.strip(at),
            _ => Vec::new(),
        }
    }

    /// The hardest pressed pad sets the one pressure value there is.
    fn pressure_changed(&mut self) -> Vec<Sent> {
        if self.poly_pressure {
            return Vec::new();
        }
        let most = self.pads.iter().copied().max().unwrap_or(0);
        if std::mem::replace(&mut self.pressure, most) == most {
            return Vec::new();
        }
        self.send(vec![0xD0, most])
    }

    fn strip(&mut self, at: Option<f32>) -> Vec<Sent> {
        let mut out = Vec::new();
        let held = std::mem::replace(&mut self.strip_held, at.is_some());
        if at.is_some() && !held {
            out.extend(self.send(vec![0x90, STRIP_NOTE, 127]));
        }
        let returns = self.strip_config & 0x20 != 0;
        let value = match at {
            Some(at) => Some((at.clamp(0.0, 1.0) * 255.0).round() as u8),
            None if held && returns => Some(if self.strip_config & 0x40 != 0 {
                128
            } else {
                0
            }),
            None => None,
        };
        if let Some(v) = value {
            if self.strip_config & 1 == 0 {
                self.strip_value = v;
            }
            out.extend(self.send(if self.strip_config & 4 != 0 {
                vec![0xB0, 1, v >> 1]
            } else {
                vec![0xE0, (v & 1) << 6, v >> 1]
            }));
        }
        if at.is_none() && held {
            out.extend(self.send(vec![0x90, STRIP_NOTE, 0]));
        }
        out
    }

    /// Let go of everything: the window that was holding it has closed.
    pub fn release(&mut self) -> Vec<Sent> {
        let mut out = Vec::new();
        for n in 0..128 {
            if self.pads[n as usize] > 0 {
                out.extend(self.touch(Touch::Pad(n, 0)));
            }
            out.extend(self.touch(Touch::Button(n, false)));
            out.extend(self.touch(Touch::Encoder(n, false)));
        }
        out.extend(self.touch(Touch::Strip(None)));
        out
    }

    // --- For the window --------------------------------------------------------
    fn light(&self, led: Led, rgb: bool) -> Value {
        let colour = |i: u8| {
            let [r, g, b, w] = self.applied[i as usize];
            if rgb {
                json!([r, g, b])
            } else {
                json!([w, w, w])
            }
        };
        json!([colour(led.from), colour(led.to), led.channel])
    }

    /// How a pad's light looks: `[from, to, channel]`, colours as 0 to 255.
    pub fn pad_light(&self, note: u8) -> Value {
        self.light(self.notes[note as usize], true)
    }

    pub fn button_light(&self, cc: u8) -> Value {
        self.light(self.ccs[cc as usize], is_rgb(cc))
    }

    /// The strip's 31 lights from the bottom up, 0 to 127.
    pub fn strip_lights(&self) -> [u8; STRIP_LEDS] {
        let c = self.strip_config;
        if c & 0b11 == 0b11 {
            return self.strip_leds.map(|v| STRIP_PALETTE[v as usize]);
        }
        let (at, middle) = (
            self.strip_value as usize * (STRIP_LEDS - 1) / 255,
            STRIP_LEDS / 2,
        );
        std::array::from_fn(|i| {
            let lit = if c & 0x08 != 0 {
                i == at
            } else if c & 0x10 != 0 {
                (middle.min(at)..=middle.max(at)).contains(&i)
            } else {
                i <= at
            };
            if lit { 127 } else { 0 }
        })
    }

    /// Everything the window shows, apart from the display's picture.
    pub fn snapshot(&self) -> Value {
        json!({
            "t": "all",
            "note": (0..128).map(|n| self.pad_light(n)).collect::<Vec<_>>(),
            "cc": (0..128).map(|n| self.button_light(n)).collect::<Vec<_>>(),
            "strip": self.strip_lights(),
            "brightness": self.brightness,
            "display": self.display_brightness,
            "mode": match self.mode { Mode::Live => "Live", Mode::User => "User", Mode::Dual => "Dual" },
            "ticks": self.ticks,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sysex(d: &mut Device, body: &[u8]) -> Vec<Sent> {
        let msg = [&SYSEX[..], body, &[0xF7]].concat();
        d.receive(Port::Live, &msg)
    }

    fn body(sent: &Sent) -> &[u8] {
        &sent.1[6..sent.1.len() - 1]
    }

    #[test]
    fn answers_as_in_the_manual() {
        let mut d = Device::default();
        // The manual's own examples.
        assert_eq!(
            body(&sysex(&mut d, &[0x04, 0x7D])[0])[..8],
            [0x04, 0x7D, 0, 0, 0, 0, 0x7F, 0x01]
        );
        sysex(
            &mut d,
            &[
                0x20, 0x10, 0x3E, 0x41, 0x44, 0x46, 0x49, 0x4B, 0x4D, 0x50, 0x52, 0x54, 0x56, 0x59,
                0x5B, 0x5D, 0x5F, 0x62,
            ],
        );
        assert_eq!(body(&sysex(&mut d, &[0x21, 0x10])[0]), [0x21, 0x10, 0x3E]);
        sysex(&mut d, &[0x14, 0x03, 0x2C, 0x02]);
        assert_eq!(
            body(&sysex(&mut d, &[0x15, 0x03])[0]),
            [0x15, 0x03, 0x2C, 0x02]
        );
        sysex(&mut d, &[0x28, 0x03, 0x06, 0x02]);
        assert_eq!(
            body(&sysex(&mut d, &[0x29, 0x03, 0x06])[0]),
            [0x29, 3, 6, 2]
        );
        assert_eq!(body(&sysex(&mut d, &[0x18])[0]), [0x18, 0x68]);
        let id = d.receive(Port::User, &[0xF0, 0x7E, 0x01, 0x06, 0x01, 0xF7]);
        assert_eq!(id[0].0, Port::User);
        assert_eq!(id[0].1[5..12], [0x00, 0x21, 0x1D, 0x67, 0x32, 0x02, 0x00]);
        assert!(d.receive(Port::Live, &[0xF0, 0x41, 1, 2, 0xF7]).is_empty());
    }

    #[test]
    fn a_new_palette_waits_until_it_is_applied() {
        let mut d = Device::default();
        d.receive(Port::Live, &[0x90, 36, 5]);
        let before = d.pad_light(36);
        sysex(&mut d, &[0x03, 5, 10, 0, 20, 0, 0x7F, 1, 0, 0]);
        assert_eq!(d.pad_light(36), before);
        sysex(&mut d, &[0x05]);
        assert_eq!(d.pad_light(36), json!([[10, 20, 255], [10, 20, 255], 0]));
    }

    #[test]
    fn animations_start_from_the_last_still_colour() {
        let mut d = Device::default();
        d.receive(Port::Live, &[0x90, 36, 127]);
        d.receive(Port::Live, &[0x99, 36, 125]);
        assert_eq!(
            d.notes[36],
            Led {
                from: 127,
                to: 125,
                channel: 9
            }
        );
        d.receive(Port::Live, &[0x91, 36, 126]); // one-shot
        d.receive(Port::Live, &[0x91, 36, 125]); // and on from where it ended
        assert_eq!(
            d.notes[36],
            Led {
                from: 126,
                to: 125,
                channel: 1
            }
        );
        d.receive(Port::Live, &[0x80, 36, 0]);
        assert_eq!(d.notes[36], Led::default());
    }

    #[test]
    fn mode_picks_the_port() {
        let mut d = Device::default();
        assert_eq!(
            d.touch(Touch::Pad(36, 100)),
            [(Port::Live, vec![0x90, 36, 100])]
        );
        d.receive(Port::User, &[0x90, 40, 127]);
        assert_eq!(d.notes[40], Led::default());
        assert_eq!(sysex(&mut d, &[0x0A, 1]).len(), 2, "told on both ports");
        assert_eq!(
            d.touch(Touch::Pad(37, 9)),
            [(Port::User, vec![0x90, 37, 9])]
        );
        assert_eq!(d.touch(Touch::Button(USER_BUTTON, true)).len(), 2);
    }

    #[test]
    fn hands_make_the_right_midi() {
        let mut d = Device::default();
        let live = |m: &[u8]| (Port::Live, m.to_vec());
        assert_eq!(d.touch(Touch::Turn(71, -4)), [live(&[0xB0, 71, 124])]);
        assert_eq!(d.touch(Touch::Turn(79, 10)), [live(&[0xB0, 79, 10])]);
        assert_eq!(d.touch(Touch::Encoder(8, true)), [live(&[0x90, 8, 127])]);
        assert!(d.touch(Touch::Encoder(8, true)).is_empty());
        assert_eq!(d.touch(Touch::Button(85, true)), [live(&[0xB0, 85, 127])]);
        d.touch(Touch::Pad(36, 50));
        d.touch(Touch::Pad(37, 60));
        assert_eq!(d.touch(Touch::Pressure(36, 99)), [live(&[0xD0, 99])]);
        assert_eq!(
            d.touch(Touch::Pad(36, 0)),
            [live(&[0xD0, 60]), live(&[0x80, 36, 0])]
        );
        let all = d.release();
        assert!(all.contains(&live(&[0x80, 37, 0])));
        assert!(all.contains(&live(&[0xB0, 85, 0])));
        assert!(all.contains(&live(&[0x90, 8, 0])));
        assert!(d.release().is_empty());
        assert!(d.touch(Touch::Pad(200, 1)).is_empty());
        assert!(d.touch(Touch::Button(255, true)).is_empty());
    }

    #[test]
    fn the_strip_follows_its_settings() {
        let mut d = Device::default();
        let live = |m: &[u8]| (Port::Live, m.to_vec());
        assert_eq!(
            d.touch(Touch::Strip(Some(1.0))),
            [live(&[0x90, 12, 127]), live(&[0xE0, 0x40, 0x7F])]
        );
        assert_eq!(d.strip_lights()[30], 127);
        assert_eq!(
            d.touch(Touch::Strip(None)),
            [live(&[0xE0, 0, 0x40]), live(&[0x90, 12, 0])]
        );
        sysex(&mut d, &[0x17, 0x0C]); // mod wheel, a point, stays where it is
        d.touch(Touch::Strip(Some(0.0)));
        assert_eq!(d.touch(Touch::Strip(Some(0.5))), [live(&[0xB0, 1, 64])]);
        assert_eq!(d.touch(Touch::Strip(None)), [live(&[0x90, 12, 0])]);
        // The computer draws the lights itself.
        sysex(&mut d, &[0x17, 0x03]);
        let mut rows = [
            0x19, 0x27, 0x24, 0x27, 0x24, 0x27, 0x24, 0x27, 0x24, 0x27, 0x24, 0x27, 0x24, 0x27,
            0x24, 0x27, 0x04,
        ];
        sysex(&mut d, &rows);
        assert_eq!(d.strip_lights()[..4], [127, 16, 16, 16]);
        rows[1] = 0;
        sysex(&mut d, &[0x17, 0x00]);
        sysex(&mut d, &rows);
        sysex(&mut d, &[0x17, 0x03]);
        assert_eq!(
            d.strip_lights()[0],
            127,
            "ignored while the Push draws them"
        );
    }
}
