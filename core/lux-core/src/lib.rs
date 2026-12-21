//! Lux core: clock, event bus, show runner and device adapters.

pub mod bus;
pub mod clock;
pub mod value;

pub use bus::{Bus, Event, Subscription};
pub use clock::{Clock, Position};
pub use value::Value;

/// Crate version, shared by the `lux` binary.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");
