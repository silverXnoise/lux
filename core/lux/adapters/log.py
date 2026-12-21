"""``adapter: log`` — logs every event sent to ``/log/out/<device>/...``.

Handy for testing a show without hardware.
"""

from __future__ import annotations

from lux import log
from lux.adapters.base import Adapter, register


@register("log")
class LogAdapter(Adapter):
    async def run(self) -> None:
        sub = self.bus.subscribe(f"/log/out/{self.name}/...", name=f"log:{self.name}")
        try:
            async for ev in sub:
                lat = ev.latency_ms
                self.log.info(
                    ev.address,
                    extra=log.fields(args=list(ev.args), latency_ms=lat and round(lat, 3)),
                )
        finally:
            sub.close()
