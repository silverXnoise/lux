//! `lux` command line. Grows into the show runner in issue #7.

use clap::Parser;

#[derive(Parser, Debug)]
#[command(name = "lux", version = lux_core::VERSION, about = "Lux show runner")]
struct Cli {}

fn main() {
    let _cli = Cli::parse();
}
