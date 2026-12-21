//! Lux core: clock, event bus, show runner and device adapters.

/// Crate version, shared by the `lux` binary.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

#[cfg(test)]
mod tests {
    #[test]
    fn version_is_set() {
        assert_eq!(super::VERSION, "0.0.1");
    }
}
