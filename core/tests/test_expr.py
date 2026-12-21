import pytest

from lux.expr import ExprError, evaluate


@pytest.mark.parametrize(
    "src,ctx,want",
    [
        ("velocity * 2", {"velocity": 100}, 200),
        ("clamp(velocity * 3)", {"velocity": 100}, 255),
        ("args[1] + 1", {"args": [0, 4]}, 5),
        ("255 if a0 > 0 else 0", {"a0": 0}, 0),
        ("min(1, 2) + abs(-3)", {}, 4),
        ("a0 >= 10 and a0 < 20", {"a0": 15}, True),
        (42, {}, 42),
    ],
)
def test_evaluate(src, ctx, want):
    assert evaluate(src, ctx) == want


@pytest.mark.parametrize(
    "src",
    ["__import__('os')", "open('x')", "a.b", "'text'", "lambda: 1", "[1, 2]", "max(x=1)"],
)
def test_rejects_unsafe(src):
    with pytest.raises(ExprError):
        evaluate(src, {"a": 1})


def test_unknown_name():
    with pytest.raises(ExprError, match="unknown name"):
        evaluate("nope + 1", {})
