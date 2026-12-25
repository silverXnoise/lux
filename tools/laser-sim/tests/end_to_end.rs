//! The whole laser path without a laser: show file, Lux, bridge program,
//! Libera, network, simulated controller.
//!
//! Needs the bridge program, so it is ignored by default:
//! `LUX_LASER_BRIDGE=... cargo test -p lux-laser-sim -- --ignored`

use std::net::Ipv4Addr;
use std::time::{Duration, Instant};

use lux_core::adapters::laser::list_controllers;
use lux_core::{Runner, Show, Value};
use lux_laser_sim::Simulator;

async fn until(what: &str, limit: Duration, mut check: impl FnMut() -> bool) -> Duration {
    let start = Instant::now();
    while !check() {
        assert!(start.elapsed() < limit, "timed out: {what}");
        tokio::time::sleep(Duration::from_millis(2)).await;
    }
    start.elapsed()
}

const LONG: Duration = Duration::from_secs(10);

// One test, because the simulator and Libera use fixed network ports.
#[tokio::test(flavor = "multi_thread")]
#[ignore = "needs lux-laser-bridge"]
async fn show_reaches_the_laser_and_goes_dark_when_it_should() {
    let sim = Simulator::start(1, Ipv4Addr::LOCALHOST).unwrap();
    let found = list_controllers(None, Duration::from_secs(2), false)
        .await
        .unwrap();
    assert!(found.iter().any(|c| c.id == sim.id()), "{found:?}");

    let show = format!(
        r#"
lux_show: 1
name: e2e
devices:
  beam:
    adapter: laser
    controller: "{}"
    max_brightness: 0.5
    zone: [-1, 0, 1, 1]
    scanner_sync: 0 # no colour delay, so colours and positions line up exactly
    layers: {{ ring: {{ shape: circle, size: 0.6, color: [0, 1, 0] }} }}
"#,
        sim.id()
    );
    let mut runner = Runner::new(Show::parse(&show, None).unwrap()).unwrap();
    let bus = runner.bus.clone();
    let connected = bus.subscribe("/laser/in/beam/connected", 16, "").unwrap();
    let armed = bus.subscribe("/laser/in/beam/armed", 16, "").unwrap();
    runner.start().await.unwrap();
    // Too early: refused, and not remembered for when the laser connects.
    bus.emit("/laser/out/beam/arm", vec![1.into()]);
    tokio::time::timeout(LONG, connected.recv()).await.unwrap();

    // Connected, with a lit picture in the show, but dark until armed.
    until("points arrive", LONG, || sim.rate() == 30_000).await;
    for _ in 0..100 {
        assert!(!sim.is_lit(), "lit before arming");
        tokio::time::sleep(Duration::from_millis(5)).await;
    }

    bus.emit("/laser/out/beam/arm", vec![1.into()]);
    let t = until("light after arming", LONG, || sim.is_lit()).await;
    println!("arm to light: {t:?}");
    tokio::time::sleep(Duration::from_millis(300)).await;
    let lit: Vec<_> = sim.picture().into_iter().filter(|p| p.is_lit()).collect();
    assert!(lit.len() > 100, "{} lit points", lit.len());
    for p in &lit {
        assert!((p.x.hypot(p.y) - 0.6).abs() < 0.02, "off the circle: {p:?}");
        assert!(p.y >= -0.001, "outside the zone: {p:?}");
        assert!(p.g <= 0.501 && p.r == 0.0 && p.b == 0.0, "colour: {p:?}");
    }

    bus.emit("/laser/out/beam/blackout", vec![1.into()]);
    let t = until("dark after blackout", LONG, || !sim.is_lit()).await;
    println!("blackout to dark: {t:?}");
    assert!(t < Duration::from_millis(500), "{t:?}");
    bus.emit("/laser/out/beam/blackout", vec![0.into()]);
    until("light again", LONG, || sim.is_lit()).await;

    bus.emit("/laser/out/beam/arm", vec![0.into()]);
    let t = until("dark after disarm", LONG, || !sim.is_lit()).await;
    println!("disarm to dark: {t:?}");
    assert!(t < Duration::from_millis(500), "{t:?}");

    // Losing the controller disarms: light must not come back on its own.
    bus.emit("/laser/out/beam/arm", vec![1.into()]);
    until("armed again", LONG, || sim.is_lit()).await;
    while armed.try_recv().is_some() {}
    drop(sim);
    let lost = tokio::time::timeout(LONG, armed.recv()).await.unwrap();
    assert_eq!(lost.args, vec![Value::Bool(false)]);
    tokio::time::sleep(Duration::from_millis(200)).await;
    let sim = Simulator::start(1, Ipv4Addr::LOCALHOST).unwrap();
    until("reconnected", LONG, || sim.rate() > 0).await;
    for _ in 0..100 {
        assert!(!sim.is_lit(), "lit after reconnecting without arming");
        tokio::time::sleep(Duration::from_millis(5)).await;
    }

    // Stopping the show while armed ends dark.
    bus.emit("/laser/out/beam/arm", vec![1.into()]);
    until("armed before stop", LONG, || sim.is_lit()).await;
    runner.stop().await;
    until("dark after stop", Duration::from_secs(1), || !sim.is_lit()).await;
    until("bridge let go", Duration::from_secs(5), || sim.rate() == 0).await;
}
