//! `lux` command line: validate and run show files (issue #7).

use std::path::PathBuf;
use std::process::ExitCode;
use std::time::Duration;

use clap::{Parser, Subcommand, ValueEnum};
use lux_core::{Runner, Show};

#[derive(Parser, Debug)]
#[command(name = "lux", version = lux_core::VERSION, about = "Lux show runner")]
struct Cli {
    /// Log level (error, warn, info, debug, trace) or a tracing filter.
    #[arg(long, default_value = "info", global = true)]
    log_level: String,
    #[arg(long, value_enum, default_value_t = LogFormat::Text, global = true)]
    log_format: LogFormat,
    #[command(subcommand)]
    cmd: Option<Cmd>,
}

#[derive(Clone, Copy, Debug, ValueEnum)]
enum LogFormat {
    Text,
    Json,
}

#[derive(Subcommand, Debug)]
enum Cmd {
    /// Check a show file without running it.
    Validate { show: PathBuf },
    /// Run a show file.
    Run {
        show: PathBuf,
        /// Stop after this many seconds (default: until Ctrl-C).
        #[arg(long)]
        duration: Option<f64>,
    },
    /// List the laser controllers this machine can reach.
    Lasers {
        /// Seconds to listen for network controllers.
        #[arg(long, default_value_t = 4.0)]
        wait: f64,
        /// Include multichannel sound cards wired to a laser.
        #[arg(long)]
        audio: bool,
    },
    /// Print the JSON Schema for show files (for editor autocompletion).
    Schema,
    /// Validate an Open Fixture Library fixture definition file and list its modes.
    Fixture { file: PathBuf },
}

fn init_logging(level: &str, format: LogFormat) {
    use tracing_subscriber::EnvFilter;
    let filter = EnvFilter::try_new(level).unwrap_or_else(|_| EnvFilter::new("info"));
    let builder = tracing_subscriber::fmt()
        .with_env_filter(filter)
        .with_writer(std::io::stderr);
    match format {
        LogFormat::Text => builder.init(),
        LogFormat::Json => builder.json().flatten_event(true).init(),
    }
}

fn main() -> ExitCode {
    let cli = Cli::parse();
    init_logging(&cli.log_level, cli.log_format);
    let Some(cmd) = cli.cmd else {
        use clap::CommandFactory;
        let _ = Cli::command().print_help();
        return ExitCode::SUCCESS;
    };
    match cmd {
        Cmd::Schema => {
            println!(
                "{}",
                serde_json::to_string_pretty(&lux_core::show::json_schema()).expect("json")
            );
            ExitCode::SUCCESS
        }
        Cmd::Validate { show } => match Show::load(&show) {
            Ok(s) => {
                println!(
                    "ok: {} ({} devices, {} mappings)",
                    s.name,
                    s.devices.len(),
                    s.mappings.len()
                );
                ExitCode::SUCCESS
            }
            Err(e) => {
                eprintln!("lux: {e}");
                ExitCode::from(2)
            }
        },
        Cmd::Lasers { wait, audio } => {
            use lux_core::adapters::laser::list_controllers;
            let wait = Duration::try_from_secs_f64(wait).unwrap_or(Duration::from_secs(4));
            let rt = tokio::runtime::Builder::new_current_thread()
                .enable_all()
                .build()
                .expect("tokio runtime");
            match rt.block_on(list_controllers(None, wait, audio)) {
                Ok(found) if found.is_empty() => {
                    println!("no laser controllers found");
                    ExitCode::SUCCESS
                }
                Ok(found) => {
                    for c in found {
                        let ip = c.ip.unwrap_or_else(|| "-".into());
                        println!("{}\t{}\t{}\t{ip}", c.name, c.kind, c.id);
                    }
                    ExitCode::SUCCESS
                }
                Err(e) => {
                    eprintln!("lux: {e:#}");
                    ExitCode::from(2)
                }
            }
        }
        Cmd::Fixture { file } => match lux_core::ofl::load(&file) {
            Ok(f) => {
                println!(
                    "ok: {} ({} categories, {} channels, {} modes)",
                    f.name,
                    f.categories.len(),
                    f.channels.len(),
                    f.modes.len()
                );
                for (name, mode) in &f.modes {
                    print!("  {name}: {} channels:", mode.channel_count());
                    for slot in &mode.slots {
                        match slot {
                            Some(key) => print!(" {key}"),
                            None => print!(" -"),
                        }
                    }
                    println!();
                }
                ExitCode::SUCCESS
            }
            Err(e) => {
                eprintln!("lux: {e:#}");
                ExitCode::from(2)
            }
        },
        Cmd::Run { show, duration } => {
            let show = match Show::load(&show) {
                Ok(s) => s,
                Err(e) => {
                    eprintln!("lux: {e}");
                    return ExitCode::from(2);
                }
            };
            let rt = tokio::runtime::Builder::new_multi_thread()
                .enable_all()
                .build()
                .expect("tokio runtime");
            let result = rt.block_on(async move {
                let mut runner = Runner::new(show)?;
                runner.run(duration.map(Duration::from_secs_f64)).await
            });
            match result {
                Ok(()) => ExitCode::SUCCESS,
                Err(e) => {
                    eprintln!("lux: {e:#}");
                    ExitCode::from(2)
                }
            }
        }
    }
}
