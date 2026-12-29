use clap::Parser;
use lux_push2_sim::{Simulator, local, window};
use tokio::net::TcpListener;

/// Pretend to be an Ableton Push 2, in a window of its own.
#[derive(Parser, Debug)]
#[command(name = "lux-push2-sim", version)]
struct Cli {
    /// Port of the panel's web page.
    #[arg(long, default_value_t = 8092)]
    port: u16,
    /// Port that Lux and other programs connect to, in place of a USB cable.
    #[arg(long, default_value_t = 9202)]
    link: u16,
    /// Don't open the window. The page still works in any browser.
    #[arg(long)]
    no_window: bool,
    /// Stop when the window has been closed.
    #[arg(long)]
    close_with_window: bool,
}

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let cli = Cli::parse();
    let taken = |port: u16| {
        move |e: std::io::Error| {
            anyhow::anyhow!("port {port} can't be used ({e}). Is the emulator already running?")
        }
    };
    let page = TcpListener::bind(local(cli.port))
        .await
        .map_err(taken(cli.port))?;
    let link = TcpListener::bind(local(cli.link))
        .await
        .map_err(taken(cli.link))?;
    let url = format!("http://{}", page.local_addr()?);
    println!("panel: {url}");
    println!("link:  tcp://{}", link.local_addr()?);
    if !cli.no_window && !window::open(&url) {
        println!("No Edge or Chrome found. Open the panel's address in a browser.");
    }
    let sim = Simulator::new();
    tokio::select! {
        done = sim.clone().serve(page, link) => done,
        () = sim.closed(), if cli.close_with_window => Ok(()),
        _ = tokio::signal::ctrl_c() => Ok(()),
    }
}
