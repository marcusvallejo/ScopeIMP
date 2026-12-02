"""Recursive evaluation of ScopeIMP expressions."""

from scopeimp.ast_nodes import (
    Add,
    And,
    Boolean,
    Equal,
    Expression,
    GreaterThan,
    LessThan,
    Multiply,
    Not,
    Number,
    Or,
    Subtract,
    Variable,
)
from scopeimp.environment import Environment, RuntimeValue


def _require_natural(value: RuntimeValue, operation: str) -> int:
    """Check for a non-negative integer, excluding Python's bool subclass."""
    if type(value) is not int:
        raise TypeError(f"{operation} requires a natural number, got {type(value).__name__}.")
    if value < 0:
        raise ValueError(f"{operation} requires a non-negative value, got {value}.")
    return value


def _require_boolean(value: RuntimeValue, operation: str) -> bool:
    """Reject integers and other truthy or falsy values as Boolean operands."""
    if type(value) is not bool:
        raise TypeError(f"{operation} requires a Boolean, got {type(value).__name__}.")
    return value


def evaluate_expression(expression: Expression, environment: Environment) -> RuntimeValue:
    """Evaluate an expression by recursively evaluating its child expressions.

    Equality requires matching operand types. AND and OR short-circuit.
    Invalid types and unsupported nodes raise TypeError; negative natural
    numbers raise ValueError. Undefined variables propagate NameError.
    """
    if isinstance(expression, Number):
        return _require_natural(expression.value, "Number")

    if isinstance(expression, Boolean):
        return _require_boolean(expression.value, "Boolean")

    if isinstance(expression, Variable):
        value = environment.lookup(expression.name)
        if type(value) is bool:
            return value
        return _require_natural(value, f"Variable {expression.name!r}")

    if isinstance(expression, (Add, Subtract, Multiply, GreaterThan, LessThan)):
        operation = type(expression).__name__
        left = _require_natural(
            evaluate_expression(expression.left, environment), operation
        )
        right = _require_natural(
            evaluate_expression(expression.right, environment), operation
        )
        if isinstance(expression, Add):
            return left + right
        if isinstance(expression, Subtract):
            return max(0, left - right)
        if isinstance(expression, Multiply):
            return left * right
        if isinstance(expression, GreaterThan):
            return left > right
        return left < right

    if isinstance(expression, Equal):
        left = evaluate_expression(expression.left, environment)
        right = evaluate_expression(expression.right, environment)
        if type(left) is not type(right):
            raise TypeError("Equal requires operands of the same type.")
        return left == right

    if isinstance(expression, And):
        left = _require_boolean(evaluate_expression(expression.left, environment), "And")
        return left and _require_boolean(
            evaluate_expression(expression.right, environment), "And"
        )

    if isinstance(expression, Or):
        left = _require_boolean(evaluate_expression(expression.left, environment), "Or")
        return left or _require_boolean(
            evaluate_expression(expression.right, environment), "Or"
        )

    if isinstance(expression, Not):
        return not _require_boolean(
            evaluate_expression(expression.operand, environment), "Not"
        )

    raise TypeError(f"Unsupported expression: {type(expression).__name__}.")
