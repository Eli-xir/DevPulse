"""Safe calculator tool.

Expressions are parsed into a Python AST and evaluated node by node against a
strict whitelist of operators, functions and constants. ``eval()`` is never
called, so input like ``__import__('os').system('rm -rf /')`` is rejected
instead of executed.
"""

from __future__ import annotations

import ast
import math
import operator

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_FUNCTIONS = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sqrt": math.sqrt,
    "log": math.log,
    "log10": math.log10,
    "log2": math.log2,
    "exp": math.exp,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "ceil": math.ceil,
    "floor": math.floor,
    "factorial": math.factorial,
}

_CONSTANTS = {"pi": math.pi, "e": math.e, "tau": math.tau}

# Guards against expressions that would hang or exhaust memory.
MAX_EXPRESSION_LENGTH = 300
MAX_EXPONENT = 1000
MAX_FACTORIAL = 500


class CalculatorError(ValueError):
    """Raised when an expression is invalid or not allowed."""


def _eval(node: ast.AST) -> float | int:
    if isinstance(node, ast.Expression):
        return _eval(node.body)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise CalculatorError(f"Only numbers are allowed, got {node.value!r}")
        return node.value

    if isinstance(node, ast.Name):
        if node.id in _CONSTANTS:
            return _CONSTANTS[node.id]
        raise CalculatorError(f"Unknown name '{node.id}'")

    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval(node.operand))

    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
            raise CalculatorError(f"Exponent too large (max {MAX_EXPONENT})")
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
            raise CalculatorError("Division by zero")
        return _BIN_OPS[type(node.op)](left, right)

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in _FUNCTIONS:
            name = getattr(node.func, "id", ast.unparse(node.func))
            raise CalculatorError(f"Function '{name}' is not allowed")
        if node.keywords:
            raise CalculatorError("Keyword arguments are not allowed")
        args = [_eval(arg) for arg in node.args]
        if node.func.id == "factorial" and args and args[0] > MAX_FACTORIAL:
            raise CalculatorError(f"factorial argument too large (max {MAX_FACTORIAL})")
        return _FUNCTIONS[node.func.id](*args)

    raise CalculatorError(f"Unsupported syntax: {type(node).__name__}")


def calculate(expression: str) -> dict:
    """Evaluate a math expression safely and return the result."""
    expression = (expression or "").strip()
    if not expression:
        return {"error": "Empty expression"}
    if len(expression) > MAX_EXPRESSION_LENGTH:
        return {"error": f"Expression too long (max {MAX_EXPRESSION_LENGTH} characters)"}

    # Accept common human notation.
    cleaned = expression.replace("^", "**").replace("×", "*").replace("÷", "/")

    try:
        tree = ast.parse(cleaned, mode="eval")
        result = _eval(tree)
    except CalculatorError as exc:
        return {"expression": expression, "error": str(exc)}
    except SyntaxError:
        return {"expression": expression, "error": "Invalid syntax"}
    except (ValueError, OverflowError, TypeError) as exc:
        return {"expression": expression, "error": f"Math error: {exc}"}

    if isinstance(result, float) and result.is_integer() and abs(result) < 1e15:
        result = int(result)
    return {"expression": expression, "result": result}


SCHEMA = {
    "type": "function",
    "function": {
        "name": "calculator",
        "description": (
            "Evaluate a math expression exactly. Use this for ANY arithmetic, including "
            "multi-step calculations and date differences (e.g. days_in_month - day_of_month). "
            "Supports + - * / // % ** ( ), sqrt, log, log10, log2, exp, sin, cos, tan, "
            "ceil, floor, round, abs, min, max, factorial and the constants pi, e, tau."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "The expression to evaluate, e.g. '(31 - 21) * 24'",
                }
            },
            "required": ["expression"],
        },
    },
}

run = calculate
