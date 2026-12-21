"""Device adapters. Each adapter is isolated: a crash restarts it, never the core."""

from lux.adapters.base import Adapter, Supervisor, register, registry

__all__ = ["Adapter", "Supervisor", "register", "registry"]
