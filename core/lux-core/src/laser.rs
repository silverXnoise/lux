//! Laser frames: shapes to points, then the safety limiter.
//!
//! Coordinates run from -1 to 1 on both axes, with 0,0 at the centre of the
//! scan area. Colours and levels run from 0 to 1.
//!
//! A galvo laser draws by steering one beam along a list of points, so shapes
//! become closely spaced points, corners get extra points to let the mirrors
//! settle, and the beam is switched off while it travels between shapes.

use std::f64::consts::TAU;

use schemars::JsonSchema;
use serde::{Deserialize, Serialize};

/// Largest move between two lit points.
const LIT_STEP: f64 = 0.03;
/// Largest move between two dark points.
const DARK_STEP: f64 = 0.08;
/// Extra points held at a sharp corner.
const CORNER_POINTS: usize = 4;
/// Dark points held before and after a jump, so the mirrors have stopped.
const SETTLE_POINTS: usize = 6;
/// Below this many frames a second the eye sees flicker.
const MIN_REFRESH_HZ: f64 = 25.0;

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Point {
    pub x: f32,
    pub y: f32,
    pub r: f32,
    pub g: f32,
    pub b: f32,
}

impl Point {
    pub fn is_lit(&self) -> bool {
        self.r > 0.0 || self.g > 0.0 || self.b > 0.0
    }

    fn blank(&mut self) {
        (self.r, self.g, self.b) = (0.0, 0.0, 0.0);
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "lowercase")]
pub enum Shape {
    /// Horizontal line.
    Line,
    Circle,
    /// Regular polygon with `sides` corners.
    Polygon,
    /// Star with `sides` tips.
    Star,
    /// Sine wave with `sides` cycles.
    Wave,
    /// The layer's own `points`.
    Path,
}

impl std::str::FromStr for Shape {
    type Err = String;
    fn from_str(s: &str) -> Result<Self, String> {
        serde_json::from_value(serde_json::Value::String(s.to_owned()))
            .map_err(|_| format!("unknown shape {s:?} (line, circle, polygon, star, wave, path)"))
    }
}

/// One shape in the picture. Layers are drawn in name order.
#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(deny_unknown_fields, default)]
pub struct Layer {
    pub shape: Shape,
    /// Radius, or half the width for lines and waves.
    pub size: f64,
    pub x: f64,
    pub y: f64,
    /// Degrees, anticlockwise.
    pub rotate: f64,
    /// Turns per second, added to `rotate`.
    pub spin: f64,
    /// Corners, tips or cycles, depending on the shape.
    pub sides: u32,
    pub color: [f64; 3],
    /// 0 hides the layer.
    pub level: f64,
    /// For `shape: path`: corner points, scaled by `size`.
    pub points: Vec<[f64; 2]>,
    /// For `shape: path`: join the last point to the first.
    pub closed: bool,
}

impl Default for Layer {
    fn default() -> Self {
        Self {
            shape: Shape::Circle,
            size: 0.5,
            x: 0.0,
            y: 0.0,
            rotate: 0.0,
            spin: 0.0,
            sides: 5,
            color: [1.0, 1.0, 1.0],
            level: 1.0,
            points: Vec::new(),
            closed: false,
        }
    }
}

impl Layer {
    pub fn validate(&self) -> Result<(), String> {
        let numbers = [
            self.size,
            self.x,
            self.y,
            self.rotate,
            self.spin,
            self.level,
        ];
        if !numbers
            .iter()
            .chain(&self.color)
            .chain(self.points.iter().flatten())
            .all(|v| v.is_finite())
        {
            return Err("values must be finite numbers".into());
        }
        if self.shape == Shape::Path && self.points.len() < 2 {
            return Err("shape path needs at least two points".into());
        }
        if self.points.len() > 2000 {
            return Err("a path can have at most 2000 points".into());
        }
        Ok(())
    }

    /// Set one parameter from bus arguments.
    pub fn set(&mut self, param: &str, args: &[crate::Value]) -> Result<(), String> {
        let num = |i: usize| {
            args.get(i)
                .and_then(crate::Value::as_f64)
                .filter(|v| v.is_finite())
                .ok_or_else(|| format!("{param} needs a number"))
        };
        let mut next = self.clone();
        match param {
            "shape" => match args.first() {
                Some(crate::Value::Str(s)) => next.shape = s.parse()?,
                _ => return Err("shape needs a name".into()),
            },
            "size" => next.size = num(0)?,
            "x" => next.x = num(0)?,
            "y" => next.y = num(0)?,
            "position" => (next.x, next.y) = (num(0)?, num(1)?),
            "rotate" => next.rotate = num(0)?,
            "spin" => next.spin = num(0)?,
            "sides" => next.sides = num(0)?.round().clamp(1.0, 100.0) as u32,
            "color" => next.color = [num(0)?, num(1)?, num(2)?],
            "level" => next.level = num(0)?,
            _ => return Err(format!("unknown layer parameter {param:?}")),
        }
        next.validate()?;
        *self = next;
        Ok(())
    }

    /// Corner points in drawing order, before placement, and whether they join up.
    fn outline(&self) -> (Vec<[f64; 2]>, bool) {
        let around = |n: usize, radius: &dyn Fn(usize) -> f64| {
            // Start at the top, so polygons and stars point up.
            (0..n)
                .map(|i| {
                    let a = TAU * (0.25 + i as f64 / n as f64);
                    [a.cos() * radius(i), a.sin() * radius(i)]
                })
                .collect::<Vec<_>>()
        };
        match self.shape {
            Shape::Line => (vec![[-1.0, 0.0], [1.0, 0.0]], false),
            Shape::Circle => (around(72, &|_| 1.0), true),
            Shape::Polygon => (around(self.sides.clamp(3, 100) as usize, &|_| 1.0), true),
            Shape::Star => {
                let tips = self.sides.clamp(3, 50) as usize;
                let radius = |i: usize| if i % 2 == 0 { 1.0 } else { 0.4 };
                (around(tips * 2, &radius), true)
            }
            Shape::Wave => {
                let cycles = self.sides.clamp(1, 20) as usize;
                let n = cycles * 16;
                let points = (0..=n)
                    .map(|i| {
                        let t = i as f64 / n as f64;
                        [t * 2.0 - 1.0, (t * cycles as f64 * TAU).sin() * 0.3]
                    })
                    .collect();
                (points, false)
            }
            Shape::Path => (self.points.clone(), self.closed),
        }
    }

    /// The outline in scan coordinates, `seconds` into the show. A closed
    /// outline ends on its first point.
    fn placed(&self, seconds: f64) -> Vec<[f64; 2]> {
        let (mut points, closed) = self.outline();
        if closed {
            points.push(points[0]);
        }
        let angle = self.rotate.to_radians() + (self.spin * seconds).fract() * TAU;
        let (sin, cos) = angle.sin_cos();
        for p in &mut points {
            let [x, y] = [p[0] * self.size, p[1] * self.size];
            *p = [x * cos - y * sin + self.x, x * sin + y * cos + self.y];
        }
        points
    }
}

fn distance(a: [f64; 2], b: [f64; 2]) -> f64 {
    (b[0] - a[0]).hypot(b[1] - a[1])
}

struct Pen {
    points: Vec<Point>,
}

impl Pen {
    fn push(&mut self, at: [f64; 2], color: [f32; 3]) {
        self.points.push(Point {
            x: at[0] as f32,
            y: at[1] as f32,
            r: color[0],
            g: color[1],
            b: color[2],
        });
    }

    fn hold(&mut self, at: [f64; 2], color: [f32; 3], count: usize) {
        for _ in 0..count {
            self.push(at, color);
        }
    }

    /// Points from `a` (not included) to `b` (included).
    fn travel(&mut self, a: [f64; 2], b: [f64; 2], color: [f32; 3], step: f64) {
        // The cap only matters for paths that run far outside the scan area.
        let n = (distance(a, b) / step).ceil().clamp(1.0, 500.0) as usize;
        for i in 1..=n {
            let t = i as f64 / n as f64;
            self.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t], color);
        }
    }

    fn jump(&mut self, a: [f64; 2], b: [f64; 2]) {
        const DARK: [f32; 3] = [0.0; 3];
        self.hold(a, DARK, SETTLE_POINTS);
        self.travel(a, b, DARK, DARK_STEP);
        self.hold(b, DARK, SETTLE_POINTS);
    }
}

/// True when the path turns by more than 30 degrees at `b`.
fn is_corner(a: [f64; 2], b: [f64; 2], c: [f64; 2]) -> bool {
    let (u, v) = ([b[0] - a[0], b[1] - a[1]], [c[0] - b[0], c[1] - b[1]]);
    let len = u[0].hypot(u[1]) * v[0].hypot(v[1]);
    len > 0.0 && (u[0] * v[0] + u[1] * v[1]) / len < 30f64.to_radians().cos()
}

/// Draw layers into one looping frame. When the picture is too long to
/// refresh without flicker at `rate` points a second, points are spread up to
/// twice as far apart. An empty picture is a short dark frame.
pub fn render<'a>(
    layers: impl IntoIterator<Item = &'a Layer>,
    master: f64,
    seconds: f64,
    rate: u32,
) -> Vec<Point> {
    let master = master.clamp(0.0, 1.0);
    let mut paths = Vec::new();
    for layer in layers {
        let level = layer.level.clamp(0.0, 1.0) * master;
        let color = layer.color.map(|c| (c.clamp(0.0, 1.0) * level) as f32);
        if color.iter().any(|&c| c > 0.0) {
            paths.push((layer.placed(seconds), color));
        }
    }
    if paths.is_empty() {
        return vec![Point::default(); SETTLE_POINTS * 2];
    }
    let points = trace(&paths, LIT_STEP);
    let budget = f64::from(rate) / MIN_REFRESH_HZ;
    let excess = points.len() as f64 / budget;
    if excess > 1.0 {
        return trace(&paths, LIT_STEP * excess.min(2.0));
    }
    points
}

fn trace(paths: &[(Vec<[f64; 2]>, [f32; 3])], step: f64) -> Vec<Point> {
    let mut pen = Pen { points: Vec::new() };
    // The frame loops, so the first jump starts where the last path ends.
    let mut at = paths
        .last()
        .and_then(|(p, _)| p.last().copied())
        .unwrap_or_default();
    for (path, color) in paths {
        pen.jump(at, path[0]);
        pen.push(path[0], *color);
        for (i, pair) in path.windows(2).enumerate() {
            pen.travel(pair[0], pair[1], *color, step);
            if path
                .get(i + 2)
                .is_some_and(|next| is_corner(pair[0], pair[1], *next))
            {
                pen.hold(pair[1], *color, CORNER_POINTS);
            }
        }
        at = path[path.len() - 1];
    }
    pen.points
}

/// Last step before a frame leaves Lux. It only ever removes light.
///
/// This is protection against mistakes in a show file, not a substitute for
/// the projector's scan-fail safety, an emergency stop or a safety assessment.
#[derive(Clone, Debug)]
pub struct Limiter {
    /// Brightest any colour channel may get, 0 to 1.
    pub max_brightness: f32,
    /// Lit area as left, bottom, right, top.
    pub zone: [f32; 4],
    /// Let the beam stand still or draw tiny pictures.
    pub allow_static_beams: bool,
    /// Points a second, to turn dwell time into points.
    pub rate: u32,
}

impl Limiter {
    /// Longest the lit beam may stay in one spot.
    const MAX_DWELL_SECONDS: f64 = 0.001;
    /// Points this close together count as one spot.
    const SPOT: f32 = 0.01;
    /// Lit pictures smaller than this in both directions go dark.
    const MIN_EXTENT: f32 = 0.05;

    pub fn apply(&self, points: &mut [Point]) {
        let [left, bottom, right, top] = self.zone;
        for p in points.iter_mut() {
            if !(p.x.is_finite() && p.y.is_finite()) {
                *p = Point::default();
            }
            let inside = (left..=right).contains(&p.x) && (bottom..=top).contains(&p.y);
            p.x = p.x.clamp(left, right);
            p.y = p.y.clamp(bottom, top);
            if !inside {
                p.blank();
            }
            for c in [&mut p.r, &mut p.g, &mut p.b] {
                let scaled = *c * self.max_brightness;
                *c = if scaled.is_finite() {
                    scaled.clamp(0.0, self.max_brightness)
                } else {
                    0.0
                };
            }
        }
        if !self.allow_static_beams {
            self.darken_static(points);
        }
    }

    fn darken_static(&self, points: &mut [Point]) {
        let mut min = [f32::MAX; 2];
        let mut max = [f32::MIN; 2];
        for p in points.iter().filter(|p| p.is_lit()) {
            min = [min[0].min(p.x), min[1].min(p.y)];
            max = [max[0].max(p.x), max[1].max(p.y)];
        }
        if (max[0] - min[0]).max(max[1] - min[1]) < Self::MIN_EXTENT {
            points.iter_mut().for_each(Point::blank);
            return;
        }
        let limit = ((f64::from(self.rate) * Self::MAX_DWELL_SECONDS) as usize).max(1);
        let mut spot: Option<(f32, f32)> = None;
        let mut held = 0;
        for p in points.iter_mut() {
            if !p.is_lit() {
                continue; // dark time doesn't move the spot
            }
            match spot {
                Some((x, y)) if (p.x - x).hypot(p.y - y) <= Self::SPOT => held += 1,
                _ => {
                    spot = Some((p.x, p.y));
                    held = 1;
                }
            }
            if held > limit {
                p.blank();
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const RATE: u32 = 30_000;

    fn limiter() -> Limiter {
        Limiter {
            max_brightness: 0.5,
            zone: [-1.0, -1.0, 1.0, 1.0],
            allow_static_beams: false,
            rate: RATE,
        }
    }

    fn lit(points: &[Point]) -> Vec<Point> {
        points.iter().copied().filter(Point::is_lit).collect()
    }

    fn layer(shape: Shape) -> Layer {
        Layer {
            shape,
            points: vec![[-1.0, 0.0], [0.0, 1.0], [1.0, 0.0]],
            ..Layer::default()
        }
    }

    #[test]
    fn circle_is_round_and_spaced() {
        let points = render([&layer(Shape::Circle)], 1.0, 0.0, RATE);
        let lit = lit(&points);
        assert!(lit.len() > 70);
        for p in &lit {
            assert!((p.x.hypot(p.y) - 0.5).abs() < 0.002, "{p:?}");
        }
        for w in points.windows(2) {
            let d = (w[1].x - w[0].x).hypot(w[1].y - w[0].y);
            let max = if w[1].is_lit() { LIT_STEP } else { DARK_STEP };
            assert!(f64::from(d) <= max + 1e-4, "step {d}");
        }
    }

    #[test]
    fn every_shape_survives_the_limiter() {
        for shape in [
            Shape::Line,
            Shape::Circle,
            Shape::Polygon,
            Shape::Star,
            Shape::Wave,
            Shape::Path,
        ] {
            let before = render([&layer(shape)], 1.0, 0.0, RATE);
            let mut after = before.clone();
            limiter().apply(&mut after);
            assert_eq!(lit(&before).len(), lit(&after).len(), "{shape:?}");
            assert!(lit(&after).iter().all(|p| p.r <= 0.5));
        }
    }

    #[test]
    fn jumps_between_layers_are_dark_and_the_loop_closes() {
        let (mut a, mut b) = (layer(Shape::Circle), layer(Shape::Circle));
        (a.x, a.size) = (-0.6, 0.2);
        (b.x, b.size) = (0.6, 0.2);
        let points = render([&a, &b], 1.0, 0.0, RATE);
        assert!(lit(&points).iter().all(|p| p.x.abs() > 0.39));
        let (first, last) = (points[0], points[points.len() - 1]);
        assert!((first.x - last.x).hypot(first.y - last.y) < 1e-6);
        assert!(!first.is_lit());
    }

    #[test]
    fn spin_and_rotate_turn_the_shape() {
        let mut l = layer(Shape::Line);
        l.spin = 0.5;
        l.rotate = -90.0;
        // Half a second at half a turn a second is +90°, which cancels -90°.
        let points = lit(&render([&l], 1.0, 0.5, RATE));
        assert!(points.iter().all(|p| p.y.abs() < 1e-5));
        let points = lit(&render([&l], 1.0, 0.0, RATE));
        assert!(points.iter().all(|p| p.x.abs() < 1e-5));
    }

    #[test]
    fn hidden_layers_and_zero_master_are_dark() {
        let mut l = layer(Shape::Star);
        assert!(lit(&render([&l], 0.0, 0.0, RATE)).is_empty());
        l.level = 0.0;
        assert!(lit(&render([&l], 1.0, 0.0, RATE)).is_empty());
        assert!(!render([], 1.0, 0.0, RATE).is_empty());
    }

    #[test]
    fn long_pictures_are_thinned() {
        let layers: Vec<Layer> = (0..12).map(|_| layer(Shape::Circle)).collect();
        let full = render(&layers, 1.0, 0.0, 1_000_000).len();
        let thinned = render(&layers, 1.0, 0.0, RATE).len();
        assert!(thinned < full, "{thinned} vs {full}");
    }

    #[test]
    fn limiter_enforces_zone() {
        let mut points = render([&layer(Shape::Circle)], 1.0, 0.0, RATE);
        let mut lim = limiter();
        lim.zone = [-1.0, 0.0, 1.0, 1.0];
        lim.apply(&mut points);
        assert!(points.iter().all(|p| p.y >= 0.0));
        let lit = lit(&points);
        assert!(!lit.is_empty() && lit.iter().any(|p| p.y > 0.4));
        // Nothing smeared along the zone edge: the circle crosses y=0 twice.
        assert!(lit.iter().filter(|p| p.y == 0.0).count() <= 2);
    }

    #[test]
    fn limiter_darkens_static_beams() {
        let beam = Point {
            x: 0.1,
            y: 0.1,
            r: 1.0,
            ..Point::default()
        };
        let mut points = vec![beam; 500];
        limiter().apply(&mut points);
        assert!(lit(&points).is_empty(), "a single spot goes dark");

        // A spot that is part of a bigger picture is cut after 1 ms, even
        // when dark points are mixed in.
        let mut points = render([&layer(Shape::Circle)], 1.0, 0.0, RATE);
        let circle = lit(&points).len();
        for _ in 0..200 {
            points.push(beam);
            points.push(Point {
                x: 0.1,
                y: 0.1,
                ..Point::default()
            });
        }
        limiter().apply(&mut points);
        assert_eq!(lit(&points).len(), circle + 30);

        let mut points = vec![beam; 500];
        let mut lim = limiter();
        lim.allow_static_beams = true;
        lim.apply(&mut points);
        assert_eq!(lit(&points).len(), 500);
    }

    #[test]
    fn limiter_handles_garbage() {
        let bad = Point {
            x: f32::NAN,
            y: 0.0,
            r: 1.0,
            g: f32::INFINITY,
            b: -1.0,
        };
        let mut points = vec![bad; 10];
        let mut lim = limiter();
        lim.allow_static_beams = true;
        lim.apply(&mut points);
        assert!(lit(&points).is_empty());
        let mut points = vec![Point { x: 0.2, ..bad }; 10];
        lim.apply(&mut points);
        assert!(
            points
                .iter()
                .all(|p| p.r == 0.5 && p.g == 0.0 && p.b == 0.0)
        );
    }

    #[test]
    fn layer_params_reject_bad_values() {
        let mut l = Layer::default();
        l.set("color", &[1.into(), 0.into(), 0.5.into()]).unwrap();
        assert_eq!(l.color, [1.0, 0.0, 0.5]);
        l.set("shape", &["star".into()]).unwrap();
        assert_eq!(l.shape, Shape::Star);
        assert!(l.set("shape", &["blob".into()]).is_err());
        assert!(l.set("shape", &["path".into()]).is_err(), "no points");
        assert_eq!(l.shape, Shape::Star, "a rejected change leaves the layer");
        assert!(l.set("size", &[f64::NAN.into()]).is_err());
        assert!(l.set("size", &[]).is_err());
        assert!(l.set("wobble", &[1.into()]).is_err());
    }
}
