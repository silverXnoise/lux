//! Lux core: clock, event bus, show runner and device adapters.

pub mod adapters;
pub mod bus;
pub mod clock;
pub mod expr;
pub mod laser;
pub mod runner;
pub mod show;
pub mod value;

pub use bus::{Bus, Event, Subscription};
pub use clock::{Clock, Position};
pub use runner::Runner;
pub use show::Show;
pub use value::Value;

/// Crate version, shared by the `lux` binary.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");
