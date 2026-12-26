"""Lux: make light shows for three projectors and four lasers, and see them in Beam."""

from . import core  # noqa: F401  (finds the rest of Lux, so it comes first)
from . import props, nodes, studio, ops, ui, link, export

PARTS = (props, nodes, studio, ops, ui, link)


def register():
    for p in PARTS:
        p.register()


def unregister():
    export.unregister()
    for p in reversed(PARTS):
        p.unregister()
