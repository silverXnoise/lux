"""Tiny safe expression evaluator for show-file mappings.

Allows numbers, names from the provided context, + - * / // % **, unary minus,
comparisons, ``a if c else b``, ``args[i]`` and the functions ``min``, ``max``,
``abs``, ``round``, ``int``, ``float``, ``clamp``. Nothing else.
"""

from __future__ import annotations

import ast
import operator
from functools import lru_cache
from typing import Any

_BIN = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}  # fmt: skip
_CMP = {
    ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
    ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
}  # fmt: skip


def _clamp(x: float, lo: float = 0, hi: float = 255) -> float:
    return max(lo, min(hi, x))


FUNCS = {
    "min": min, "max": max, "abs": abs, "round": round,
    "int": int, "float": float, "clamp": _clamp,
}  # fmt: skip


class ExprError(ValueError):
    pass


@lru_cache(maxsize=512)
def parse(src: str) -> ast.Expression:
    try:
        tree = ast.parse(src, mode="eval")
    except SyntaxError as e:
        raise ExprError(f"bad expression {src!r}: {e.msg}") from None
    _check(tree.body, src)
    return tree


def _check(node: ast.AST, src: str) -> None:
    ok = (
        ast.Constant, ast.Name, ast.BinOp, ast.UnaryOp, ast.Compare, ast.IfExp,
        ast.Subscript, ast.Call, ast.Load, ast.USub, ast.UAdd, ast.BoolOp,
        ast.And, ast.Or, ast.Not,
        *_BIN, *_CMP,
    )  # fmt: skip
    for child in ast.walk(node):
        if not isinstance(child, ok):
            raise ExprError(f"not allowed in expression {src!r}: {type(child).__name__}")
        if isinstance(child, ast.Call) and not (
            isinstance(child.func, ast.Name) and child.func.id in FUNCS and not child.keywords
        ):
            raise ExprError(f"only {sorted(FUNCS)} may be called in {src!r}")
        if isinstance(child, ast.Constant) and not isinstance(child.value, int | float):
            raise ExprError(f"only numeric constants allowed in {src!r}")


def evaluate(src: str | float | int, ctx: dict[str, Any]) -> Any:
    if isinstance(src, int | float):
        return src
    return _eval(parse(str(src)).body, ctx)


def _eval(n: ast.AST, ctx: dict[str, Any]) -> Any:
    if isinstance(n, ast.Constant):
        return n.value
    if isinstance(n, ast.Name):
        if n.id in ctx:
            return ctx[n.id]
        raise ExprError(f"unknown name {n.id!r}")
    if isinstance(n, ast.BinOp):
        return _BIN[type(n.op)](_eval(n.left, ctx), _eval(n.right, ctx))
    if isinstance(n, ast.UnaryOp):
        v = _eval(n.operand, ctx)
        return -v if isinstance(n.op, ast.USub) else (not v if isinstance(n.op, ast.Not) else v)
    if isinstance(n, ast.BoolOp):
        vals = (_eval(v, ctx) for v in n.values)
        return all(vals) if isinstance(n.op, ast.And) else any(vals)
    if isinstance(n, ast.Compare):
        left = _eval(n.left, ctx)
        for op, right_node in zip(n.ops, n.comparators, strict=True):
            right = _eval(right_node, ctx)
            if not _CMP[type(op)](left, right):
                return False
            left = right
        return True
    if isinstance(n, ast.IfExp):
        return _eval(n.body, ctx) if _eval(n.test, ctx) else _eval(n.orelse, ctx)
    if isinstance(n, ast.Subscript):
        return _eval(n.value, ctx)[_eval(n.slice, ctx)]
    if isinstance(n, ast.Call):
        return FUNCS[n.func.id](*(_eval(a, ctx) for a in n.args))
    raise ExprError(f"unsupported node {type(n).__name__}")
