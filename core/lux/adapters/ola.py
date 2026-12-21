"""``adapter: ola`` — DMX out through the Open Lighting Architecture daemon.

Config::

    rig: { adapter: ola, universe: 1, host: "localhost:9090", fps: 40 }

Publish ``/dmx/out/<dev>/<channel> value [value ...]`` (channels 1–512,
values 0–255). Several values fill consecutive channels. Frames are sent at
``fps`` when something changed, plus a keep-alive once a second.

A blackout frame is sent on start.

Uses olad's built-in HTTP endpoint (``POST /set_dmx``), so no OLA Python
bindings are needed. Sending happens in a worker thread with a short timeout,
so a hung olad can't stall the core; frames that pile up are coalesced.
"""

from __future__ import annotations

import asyncio
import time
import urllib.parse
import urllib.request
from collections.abc import Callable

from lux.adapters.base import Adapter, register
from lux.bus import Event

Sender = Callable[[int, bytes], None]


def http_sender(host: str, timeout: float = 0.5) -> Sender:
    url = f"http://{host}/set_dmx"

    def send(universe: int, frame: bytes) -> None:
        body = urllib.parse.urlencode({"u": universe, "d": ",".join(map(str, frame))}).encode()
        with urllib.request.urlopen(url, body, timeout=timeout) as r:  # noqa: S310
            r.read()

    return send


class DmxFrame:
    def __init__(self, size: int = 512) -> None:
        self.data = bytearray(size)
        self.dirty = False
        self.pending_origin: int | None = None

    def apply(self, ev: Event, device: str) -> None:
        last = ev.address.rsplit("/", 1)[-1]
        start = int(last)
        if not 1 <= start <= len(self.data):
            raise ValueError(f"DMX channel {start} out of range 1–{len(self.data)}")
        for i, v in enumerate(ev.args):
            ch = start + i
            if ch > len(self.data):
                break
            self.data[ch - 1] = max(0, min(255, int(round(float(v)))))
        self.dirty = True
        origin = ev.origin_ns or ev.ts_ns
        if self.pending_origin is None or origin < self.pending_origin:
            self.pending_origin = origin


@register("ola")
class OlaAdapter(Adapter):
    def __init__(self, name, config, bus, sender: Sender | None = None) -> None:
        super().__init__(name, config, bus)
        self.universe = int(config.get("universe", 1))
        self.fps = float(config.get("fps", 40))
        self.keepalive_s = float(config.get("keepalive", 1.0))
        self.sender = sender or http_sender(config.get("host", "localhost:9090"))
        self.frame = DmxFrame()
        self.frames_sent = 0
        self.latencies_ms: list[float] = []

    async def run(self) -> None:
        sub = self.bus.subscribe(f"/dmx/out/{self.name}/*", name=f"dmx:{self.name}")
        sender = asyncio.create_task(self._frame_loop())
        try:
            async for ev in sub:
                try:
                    self.frame.apply(ev, self.name)
                except (ValueError, TypeError) as e:
                    self.log.warning("bad DMX event", extra={"fields": {"error": str(e)}})
        finally:
            sub.close()
            sender.cancel()

    async def _frame_loop(self) -> None:
        period = 1.0 / self.fps
        last_sent = float("-inf")  # always send an initial blackout frame
        last_report = time.monotonic()
        while True:
            await asyncio.sleep(period)
            now = time.monotonic()
            if not self.frame.dirty and now - last_sent < self.keepalive_s:
                continue
            data, origin = bytes(self.frame.data), self.frame.pending_origin
            self.frame.dirty, self.frame.pending_origin = False, None
            try:
                await asyncio.to_thread(self.sender, self.universe, data)
            except Exception as e:  # network / olad down: log, keep going
                self.log.warning("DMX send failed", extra={"fields": {"error": str(e)}})
                self.frame.dirty = True
                continue
            last_sent = now
            self.frames_sent += 1
            if origin is not None:
                lat = (time.perf_counter_ns() - origin) / 1e6
                self.latencies_ms.append(lat)
                self.log.debug("DMX frame", extra={"fields": {"latency_ms": round(lat, 3)}})
            if now - last_report >= 10 and self.latencies_ms:
                lats = sorted(self.latencies_ms)
                self.log.info(
                    "DMX latency",
                    extra={
                        "fields": {
                            "frames": self.frames_sent,
                            "p50_ms": round(lats[len(lats) // 2], 2),
                            "max_ms": round(lats[-1], 2),
                        }
                    },
                )
                self.latencies_ms.clear()
                last_report = now
