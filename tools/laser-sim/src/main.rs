use std::net::{Ipv4Addr, TcpListener};

use clap::Parser;
use lux_laser_sim::{Simulator, preview_address};

/// Pretend to be a laser controller and show the picture in a browser.
#[derive(Parser, Debug)]
#[command(name = "lux-laser-sim", version)]
struct Cli {
    /// Simulator number, for running several side by side. Number 0 poses as
    /// real hardware, for software that skips virtual controllers (Libera Link).
    #[arg(long, default_value_t = 1)]
    number: u8,
    /// Port of the preview page. Each further simulator needs its own.
    #[arg(long, default_value_t = 8088)]
    port: u16,
    /// Where to announce the controller. Use your network's broadcast address
    /// to reach other machines.
    #[arg(long, default_value_t = Ipv4Addr::LOCALHOST)]
    announce: Ipv4Addr,
}

fn main() -> anyhow::Result<()> {
    let cli = Cli::parse();
    let listener = TcpListener::bind(preview_address(cli.port))?;
    let sim = Simulator::start(cli.number, cli.announce)?;
    println!("simulated laser {} is running", sim.id());
    println!("preview: http://{}", preview_address(cli.port));
    sim.serve_preview(listener)
}
