"""Structured logging (issue #7).

Every record carries a monotonic ``t_ns`` timestamp (``time.perf_counter_ns``)
so latency between inputs and outputs can be computed from the log. Extra
fields passed via ``extra={"fields": {...}}`` appear as JSON keys (``--log-format
json``) or as ``key=value`` pairs (text).
"""

from __future__ import annotations

import json
import logging
import sys
import time
from typing import Any


class _TimestampFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "t_ns"):
            record.t_ns = time.perf_counter_ns()
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data: dict[str, Any] = {
            "t": round(record.created, 6),
            "t_ns": record.t_ns,
            "level": record.levelname.lower(),
            "logger": record.name,
            "msg": record.getMessage(),
        }
        data.update(getattr(record, "fields", {}) or {})
        if record.exc_info:
            data["exc"] = self.formatException(record.exc_info)
        return json.dumps(data, default=str)


class TextFormatter(logging.Formatter):
    def __init__(self) -> None:
        super().__init__("%(asctime)s %(levelname)-5s %(name)s: %(message)s", "%H:%M:%S")

    def format(self, record: logging.LogRecord) -> str:
        line = super().format(record)
        fields = getattr(record, "fields", None)
        if fields:
            line += " " + " ".join(f"{k}={v}" for k, v in fields.items())
        return line


def setup(level: str = "info", fmt: str = "text", stream=None) -> None:
    handler = logging.StreamHandler(stream or sys.stderr)
    handler.addFilter(_TimestampFilter())
    handler.setFormatter(JsonFormatter() if fmt == "json" else TextFormatter())
    root = logging.getLogger("lux")
    root.handlers[:] = [handler]
    root.setLevel(level.upper())
    root.propagate = False


def get(name: str) -> logging.Logger:
    return logging.getLogger(f"lux.{name}")


def fields(**kw: Any) -> dict[str, Any]:
    """Shorthand: ``log.info("msg", extra=fields(a=1))``."""
    return {"fields": kw}
