"""Adapter base class, registry and supervisor."""

from __future__ import annotations

import asyncio
from typing import Any, ClassVar

from lux import log
from lux.bus import Bus

registry: dict[str, type[Adapter]] = {}


def register(name: str):
    def deco(cls: type[Adapter]) -> type[Adapter]:
        cls.kind = name
        registry[name] = cls
        return cls

    return deco


class Adapter:
    """One device. Subclasses implement :meth:`run` and talk only to the bus.

    Inputs publish under ``/<kind>/in/<device>/...``; outputs subscribe to
    ``/<kind>/out/<device>/...``.
    """

    kind: ClassVar[str] = "base"

    def __init__(self, name: str, config: dict[str, Any], bus: Bus) -> None:
        self.name = name
        self.config = config
        self.bus = bus
        self.log = log.get(f"adapter.{name}")

    async def run(self) -> None:  # pragma: no cover - abstract
        raise NotImplementedError

    async def close(self) -> None:
        """Release devices. Called after run() exits or is cancelled."""


def create(name: str, config: dict[str, Any], bus: Bus) -> Adapter:
    kind = config["adapter"]
    if kind not in registry:
        # Import optional adapter modules lazily so missing extras only matter when used.
        import importlib

        try:
            importlib.import_module(f"lux.adapters.{kind}")
        except ImportError as e:
            raise ValueError(f"device {name!r}: adapter {kind!r} unavailable ({e})") from None
    if kind not in registry:
        raise ValueError(f"device {name!r}: unknown adapter {kind!r}")
    return registry[kind](name, config, bus)


class Supervisor:
    """Runs adapters as tasks and restarts any that crash, with backoff."""

    def __init__(self, max_backoff: float = 5.0) -> None:
        self.max_backoff = max_backoff
        self.tasks: dict[str, asyncio.Task[None]] = {}
        self.restarts: dict[str, int] = {}
        self.log = log.get("supervisor")

    def start(self, adapter: Adapter) -> None:
        self.restarts[adapter.name] = 0
        self.tasks[adapter.name] = asyncio.create_task(
            self._keep_alive(adapter), name=f"adapter:{adapter.name}"
        )

    async def _keep_alive(self, adapter: Adapter) -> None:
        backoff = 0.1
        while True:
            try:
                await adapter.run()
                self.log.info("adapter exited", extra=log.fields(device=adapter.name))
                return
            except asyncio.CancelledError:
                raise
            except Exception:
                self.restarts[adapter.name] += 1
                self.log.exception(
                    "adapter crashed, restarting",
                    extra=log.fields(device=adapter.name, backoff_s=backoff),
                )
            finally:
                try:
                    await adapter.close()
                except Exception:
                    self.log.exception("adapter close failed")
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, self.max_backoff)

    async def stop(self) -> None:
        for t in self.tasks.values():
            t.cancel()
        await asyncio.gather(*self.tasks.values(), return_exceptions=True)
        self.tasks.clear()
