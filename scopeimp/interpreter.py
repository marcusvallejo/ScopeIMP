"""Expression evaluation and command execution for ScopeIMP."""

from scopeimp.ast_nodes import (
    Add,
    And,
    Assign,
    Block,
    Boolean,
    Command,
    Equal,
    Expression,
    GreaterThan,
    If,
    LessThan,
    Let,
    Multiply,
    Not,
    Number,
    Or,
    Repeat,
    Return,
    Sequence,
    Shadow,
    Skip,
    Subtract,
    Variable,
    While,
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


def execute_command(command: Command, environment: Environment) -> RuntimeValue | None:
    """Execute a command, returning a program return value or None.

    None means normal completion. A runtime value, including 0 or False,
    propagates Return through enclosing commands. Blocks and repeat
    iterations always remove their local scopes, including on errors.
    Declared types are left to the static type checker.
    """
    if isinstance(command, Skip):
        return None

    if isinstance(command, Let):
        value = evaluate_expression(command.initializer, environment)
        environment.declare(command.name, value)
        return None

    if isinstance(command, Shadow):
        value = evaluate_expression(command.initializer, environment)
        environment.shadow(command.name, value)
        return None

    if isinstance(command, Assign):
        value = evaluate_expression(command.expression, environment)
        environment.assign(command.name, value)
        return None

    if isinstance(command, Sequence):
        result = execute_command(command.first, environment)
        if result is not None:
            return result
        return execute_command(command.second, environment)

    if isinstance(command, Block):
        environment.push_scope()
        try:
            return execute_command(command.body, environment)
        finally:
            environment.pop_scope()

    if isinstance(command, If):
        condition = _require_boolean(
            evaluate_expression(command.condition, environment), "If"
        )
        branch = command.true_branch if condition else command.false_branch
        return execute_command(branch, environment)

    if isinstance(command, While):
        while _require_boolean(
            evaluate_expression(command.condition, environment), "While"
        ):
            result = execute_command(command.body, environment)
            if result is not None:
                return result
        return None

    if isinstance(command, Repeat):
        count = _require_natural(
            evaluate_expression(command.count, environment), "Repeat"
        )
        for _ in range(count):
            environment.push_scope()
            try:
                result = execute_command(command.body, environment)
            finally:
                environment.pop_scope()
            if result is not None:
                return result
        return None

    if isinstance(command, Return):
        return evaluate_expression(command.expression, environment)

    raise TypeError(f"Unsupported command: {type(command).__name__}.")
