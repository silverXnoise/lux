"""Show-file loading and validation (ADR 0003)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

import jsonschema
import yaml

from lux import expr


class ShowError(ValueError):
    pass


class _Loader(yaml.SafeLoader):
    """SafeLoader with YAML 1.2 booleans: only true/false, so ``on:`` stays a string key."""


_Loader.yaml_implicit_resolvers = {
    k: [(tag, rx) for tag, rx in v if tag != "tag:yaml.org,2002:bool"]
    for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_Loader.add_implicit_resolver(
    "tag:yaml.org,2002:bool", re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"), list("tTfF")
)


@dataclass
class Action:
    address: str
    args: list[Any]  # expressions
    kind: str  # "set" | "emit"


@dataclass
class Mapping:
    on: str
    actions: list[Action]
    when: str | None = None


@dataclass
class Show:
    name: str
    bpm: float = 120.0
    beats_per_bar: int = 4
    clock_source: str = "internal"
    autostart: bool = True
    devices: dict[str, dict[str, Any]] = field(default_factory=dict)
    mappings: list[Mapping] = field(default_factory=list)
    path: Path | None = None


def _schema() -> dict[str, Any]:
    text = resources.files("lux.schema").joinpath("show.schema.json").read_text()
    return json.loads(text)


def parse(data: Any, path: Path | None = None) -> Show:
    where = f" in {path}" if path else ""
    try:
        jsonschema.validate(data, _schema())
    except jsonschema.ValidationError as e:
        loc = "/".join(str(p) for p in e.absolute_path) or "(top level)"
        raise ShowError(f"invalid show{where} at {loc}: {e.message}") from None

    clock = data.get("clock", {})
    devices = data.get("devices", {})
    show = Show(
        name=data["name"],
        bpm=float(clock.get("bpm", 120)),
        beats_per_bar=int(clock.get("beats_per_bar", 4)),
        clock_source=clock.get("source", "internal"),
        autostart=bool(clock.get("autostart", True)),
        devices=devices,
        path=path,
    )
    if show.clock_source != "internal" and show.clock_source not in devices:
        raise ShowError(f"clock source {show.clock_source!r}{where} is not a device")

    for i, m in enumerate(data.get("mappings", [])):
        raw = m["do"] if isinstance(m["do"], list) else [m["do"]]
        actions = []
        for a in raw:
            if "set" in a:
                actions.append(Action(a["set"], [a["value"]], "set"))
            else:
                actions.append(Action(a["emit"], list(a.get("args", [])), "emit"))
        mapping = Mapping(m["on"], actions, m.get("when"))
        for src in [mapping.when, *(x for a in actions for x in a.args)]:
            if isinstance(src, str):
                try:
                    expr.parse(src)
                except expr.ExprError as e:
                    raise ShowError(f"mapping {i}{where}: {e}") from None
        show.mappings.append(mapping)
    return show


def load(path: str | Path) -> Show:
    path = Path(path)
    try:
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=_Loader)  # noqa: S506
    except yaml.YAMLError as e:
        raise ShowError(f"{path}: YAML error: {e}") from None
    return parse(data, path)
