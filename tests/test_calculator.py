import pytest

from devpulse.tools.calculator import calculate


@pytest.mark.parametrize(
    "expr, expected",
    [
        ("2 + 3 * 4", 14),
        ("(31 - 21)", 10),
        ("2^10", 1024),
        ("sqrt(144) + 1", 13),
        ("10 / 4", 2.5),
        ("-5 + 2", -3),
        ("round(pi, 2)", 3.14),
        ("factorial(5)", 120),
        ("max(3, 9, 4) % 4", 1),
    ],
)
def test_valid_expressions(expr, expected):
    assert calculate(expr)["result"] == expected


@pytest.mark.parametrize(
    "expr",
    [
        "__import__('os').system('echo hacked')",
        "open('secrets.txt').read()",
        "(1).__class__",
        "[x for x in range(10)]",
        "lambda: 1",
        "'a' * 5",
        "x + 1",
    ],
)
def test_rejects_code_injection(expr):
    result = calculate(expr)
    assert "error" in result and "result" not in result


def test_guards():
    assert "error" in calculate("1 / 0")
    assert "error" in calculate("9 ** 99999")
    assert "error" in calculate("factorial(100000)")
    assert "error" in calculate("")
    assert "error" in calculate("1 +" )
