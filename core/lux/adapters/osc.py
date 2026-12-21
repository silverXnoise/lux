"""``adapter: osc`` — OSC over UDP (python-osc).

Config::

    touch: { adapter: osc, listen: "0.0.0.0:9000", send: "192.168.1.20:9001" }

Incoming ``/foo/bar 1 2`` is published as ``/osc/in/<dev>/foo/bar 1 2``.
Anything published to ``/osc/out/<dev>/foo/bar`` is sent as ``/foo/bar``.
"""

from __future__ import annotations

import asyncio

from lux.adapters.base import Adapter, register
from lux.bus import Event


def parse_hostport(s: str, default_host: str = "127.0.0.1") -> tuple[str, int]:
    host, _, port = s.rpartition(":")
    return (host or default_host, int(port))


@register("osc")
class OscAdapter(Adapter):
    def __init__(self, name, config, bus) -> None:
        super().__init__(name, config, bus)
        self._transport = None
        self.bound: tuple[str, int] | None = None

    def _on_message(self, address: str, *args) -> None:
        self.bus.publish(Event(f"/osc/in/{self.name}{address}", args, source=self.name))

    async def run(self) -> None:
        from pythonosc.dispatcher import Dispatcher
        from pythonosc.osc_server import AsyncIOOSCUDPServer
        from pythonosc.udp_client import SimpleUDPClient

        tasks = []
        if listen := self.config.get("listen"):
            disp = Dispatcher()
            disp.set_default_handler(self._on_message)
            server = AsyncIOOSCUDPServer(
                parse_hostport(listen, "0.0.0.0"), disp, asyncio.get_running_loop()
            )
            self._transport, _ = await server.create_serve_endpoint()
            self.bound = self._transport.get_extra_info("sockname")[:2]
            self.log.info("OSC listening", extra={"fields": {"addr": f"{self.bound}"}})
        if send := self.config.get("send"):
            client = SimpleUDPClient(*parse_hostport(send))
            tasks.append(asyncio.create_task(self._send_loop(client)))
        try:
            await asyncio.gather(*tasks) if tasks else await asyncio.Event().wait()
        finally:
            for t in tasks:
                t.cancel()

    async def _send_loop(self, client) -> None:
        prefix = f"/osc/out/{self.name}"
        sub = self.bus.subscribe(f"{prefix}/...", name=f"osc-out:{self.name}")
        try:
            async for ev in sub:
                client.send_message(ev.address.removeprefix(prefix) or "/", list(ev.args))
        finally:
            sub.close()

    async def close(self) -> None:
        if self._transport is not None:
            self._transport.close()
            self._transport = None
