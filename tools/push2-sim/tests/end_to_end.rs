//! A Lux show and the emulated Push, over the link that stands in for USB.

use std::time::Duration;

use futures_util::{SinkExt, StreamExt};
use lux_core::{Runner, Show};
use lux_push2_sim::{Simulator, device::Touch, local};
use serde_json::{Value, json};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio_tungstenite::tungstenite::{Message, client::IntoClientRequest};

/// A running emulator: itself, its page's port and its link's port.
async fn start() -> (std::sync::Arc<Simulator>, u16, u16) {
    let page = TcpListener::bind(local(0)).await.unwrap();
    let link = TcpListener::bind(local(0)).await.unwrap();
    let ports = (
        page.local_addr().unwrap().port(),
        link.local_addr().unwrap().port(),
    );
    let sim = Simulator::new();
    tokio::spawn(sim.clone().serve(page, link));
    (sim, ports.0, ports.1)
}

async fn until(what: &str, mut yes: impl FnMut() -> bool) {
    for _ in 0..500 {
        if yes() {
            return;
        }
        tokio::time::sleep(Duration::from_millis(10)).await;
    }
    panic!("waited too long for {what}");
}

#[tokio::test(flavor = "multi_thread")]
async fn a_show_hears_the_pads_and_lights_them() {
    let (sim, _, link) = start().await;
    let show = Show::parse(
        &format!(
            r#"
lux_show: 1
name: Pads light up
devices:
  push: {{ adapter: midi, port: "tcp://127.0.0.1:{link}" }}
mappings:
  - on: /midi/in/push/note/*
    do: {{ emit: "/midi/out/push/note/99", args: ["velocity"] }}
"#
        ),
        None,
    )
    .unwrap();
    let mut runner = Runner::new(show).unwrap();
    tokio::spawn(async move { runner.run(Some(Duration::from_secs(20))).await });
    until("Lux to connect", || sim.state()["hosts"] == 1).await;
    tokio::time::sleep(Duration::from_millis(100)).await;
    sim.touch(Touch::Pad(36, 127));
    until("the light", || {
        sim.state()["note"][99][0] == json!([255, 0, 0])
    })
    .await;
    sim.touch(Touch::Pad(36, 0));
    until("the dark", || {
        sim.state()["note"][99][0] == json!([0, 0, 0])
    })
    .await;
}

#[tokio::test(flavor = "multi_thread")]
async fn the_window_plays_and_lets_go_when_it_closes() {
    let (sim, page, link) = start().await;
    let mut cable = TcpStream::connect(local(link)).await.unwrap();
    until("the cable", || sim.state()["hosts"] == 1).await;
    let (mut window, _) = tokio_tungstenite::connect_async(format!("ws://127.0.0.1:{page}/"))
        .await
        .unwrap();
    let first: Value = match window.next().await.unwrap().unwrap() {
        Message::Text(t) => serde_json::from_str(&t).unwrap(),
        other => panic!("{other:?}"),
    };
    assert_eq!(first["t"], "all");
    window
        .send(Message::text(r#"{"k":"button","n":49,"v":127}"#))
        .await
        .unwrap();
    let mut packet = [0; 8];
    cable.read_exact(&mut packet).await.unwrap();
    assert_eq!(packet, [1, 0, 0, 0, 3, 0xB0, 49, 127]);
    drop(window);
    cable.read_exact(&mut packet).await.unwrap();
    assert_eq!(packet, [1, 0, 0, 0, 3, 0xB0, 49, 0]);
    // A bad packet ends that connection, and nothing else.
    cable.write_all(&[9, 0, 0, 0, 0]).await.unwrap();
    until("the cable to go", || sim.state()["hosts"] == 0).await;
}

#[tokio::test(flavor = "multi_thread")]
async fn other_web_pages_are_refused() {
    let (_sim, page, _) = start().await;
    let mut request = format!("ws://127.0.0.1:{page}/")
        .into_client_request()
        .unwrap();
    request
        .headers_mut()
        .insert("origin", "https://example.com".parse().unwrap());
    assert!(tokio_tungstenite::connect_async(request).await.is_err());
}
