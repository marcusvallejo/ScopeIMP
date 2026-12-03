"""Static expression and command checks for ScopeIMP's Nat and Bool types."""

from typing import Literal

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

TypeName = Literal["Nat", "Bool"]


def _normalize_type(declared_type: str) -> TypeName:
    """Accept canonical type names and spellings used in existing examples."""
    if declared_type in ("Nat", "nat", "int"):
        return "Nat"
    if declared_type in ("Bool", "bool"):
        return "Bool"
    raise TypeError(f"Unknown declared type {declared_type!r}; expected Nat or Bool.")


class TypeEnvironment:
    """A stack of declared types, independent of the runtime environment."""

    def __init__(self) -> None:
        self._scopes: list[dict[str, TypeName]] = [{}]

    def push_scope(self) -> None:
        """Enter a fresh lexical scope."""
        self._scopes.append({})

    def pop_scope(self) -> None:
        """Leave the current scope without removing the global scope."""
        if len(self._scopes) == 1:
            raise RuntimeError("Cannot remove the global type scope.")
        self._scopes.pop()

    def lookup(self, name: str) -> TypeName:
        """Find the nearest declared type, or reject an undeclared variable."""
        for scope in reversed(self._scopes):
            if name in scope:
                return scope[name]
        raise NameError(f"Undeclared variable: {name!r}.")

    def declare(self, name: str, declared_type: str) -> None:
        """Declare a name only if it is absent from every active scope."""
        variable_type = _normalize_type(declared_type)
        if any(name in scope for scope in self._scopes):
            raise ValueError(f"Variable {name!r} is already declared in an active scope.")
        self._scopes[-1][name] = variable_type

    def shadow(self, name: str, declared_type: str) -> None:
        """Explicitly hide an enclosing binding with a new local declaration."""
        variable_type = _normalize_type(declared_type)
        if name in self._scopes[-1]:
            raise ValueError(f"Variable {name!r} is already declared in the current scope.")
        if not any(name in scope for scope in self._scopes[:-1]):
            raise NameError(f"Cannot shadow {name!r}: no enclosing binding exists.")
        self._scopes[-1][name] = variable_type

    def copy(self) -> "TypeEnvironment":
        """Copy each scope so alternative control-flow paths stay independent."""
        environment = TypeEnvironment()
        environment._scopes = [scope.copy() for scope in self._scopes]
        return environment


def _require_type(actual: TypeName, expected: TypeName, context: str) -> None:
    if actual != expected:
        raise TypeError(f"{context} requires {expected}, got {actual}.")


def check_expression(expression: Expression, environment: TypeEnvironment) -> TypeName:
    """Infer an expression's type without evaluating it.

    All operands are checked, including the right side of AND and OR.
    Malformed literals and incompatible operands raise TypeError.
    """
    if isinstance(expression, Number):
        if type(expression.value) is not int or expression.value < 0:
            raise TypeError("A Nat literal must contain a non-negative integer, excluding bool.")
        return "Nat"

    if isinstance(expression, Boolean):
        if type(expression.value) is not bool:
            raise TypeError("A Bool literal must contain a Boolean.")
        return "Bool"

    if isinstance(expression, Variable):
        return environment.lookup(expression.name)

    if isinstance(expression, (Add, Subtract, Multiply, GreaterThan, LessThan)):
        operation = type(expression).__name__
        _require_type(check_expression(expression.left, environment), "Nat", operation)
        _require_type(check_expression(expression.right, environment), "Nat", operation)
        if isinstance(expression, (GreaterThan, LessThan)):
            return "Bool"
        return "Nat"

    if isinstance(expression, Equal):
        left = check_expression(expression.left, environment)
        right = check_expression(expression.right, environment)
        if left != right:
            raise TypeError(f"Equal requires matching operand types, got {left} and {right}.")
        return "Bool"

    if isinstance(expression, (And, Or)):
        operation = type(expression).__name__
        _require_type(check_expression(expression.left, environment), "Bool", operation)
        _require_type(check_expression(expression.right, environment), "Bool", operation)
        return "Bool"

    if isinstance(expression, Not):
        _require_type(check_expression(expression.operand, environment), "Bool", "Not")
        return "Bool"

    raise TypeError(f"Unsupported expression: {type(expression).__name__}.")


def check_command(command: Command, environment: TypeEnvironment | None = None) -> None:
    """Check a command, updating declared types or raising a static error.

    A missing environment starts a fresh global type scope. All syntax is
    checked, including both branches, loop bodies, and code after Return.
    IF branches must leave matching declarations; WHILE bodies must not
    add unscoped declarations. Use Block for local declarations in either.
    """
    if environment is None:
        environment = TypeEnvironment()

    if isinstance(command, Skip):
        return

    if isinstance(command, (Let, Shadow)):
        declared_type = _normalize_type(command.declared_type)
        # A shadow's initializer refers to the old binding until declaration.
        initializer_type = check_expression(command.initializer, environment)
        _require_type(initializer_type, declared_type, f"Initializer for {command.name!r}")
        if isinstance(command, Let):
            environment.declare(command.name, declared_type)
        else:
            environment.shadow(command.name, declared_type)
        return

    if isinstance(command, Assign):
        declared_type = environment.lookup(command.name)
        expression_type = check_expression(command.expression, environment)
        _require_type(expression_type, declared_type, f"Assignment to {command.name!r}")
        return

    if isinstance(command, Sequence):
        check_command(command.first, environment)
        check_command(command.second, environment)
        return

    if isinstance(command, Block):
        environment.push_scope()
        try:
            check_command(command.body, environment)
        finally:
            environment.pop_scope()
        return

    if isinstance(command, If):
        _require_type(check_expression(command.condition, environment), "Bool", "If condition")
        true_environment = environment.copy()
        false_environment = environment.copy()
        check_command(command.true_branch, true_environment)
        check_command(command.false_branch, false_environment)
        if true_environment._scopes != false_environment._scopes:
            raise TypeError(
                "If branches must leave matching declarations and types; "
                "use Block for branch-local declarations."
            )
        environment._scopes = true_environment._scopes
        return

    if isinstance(command, While):
        _require_type(check_expression(command.condition, environment), "Bool", "While condition")
        body_environment = environment.copy()
        check_command(command.body, body_environment)
        if body_environment._scopes != environment._scopes:
            raise TypeError("While declarations must be local to a Block.")
        return

    if isinstance(command, Repeat):
        _require_type(check_expression(command.count, environment), "Nat", "Repeat count")
        environment.push_scope()
        try:
            check_command(command.body, environment)
        finally:
            environment.pop_scope()
        return

    if isinstance(command, Return):
        _require_type(check_expression(command.expression, environment), "Nat", "Return")
        return

    raise TypeError(f"Unsupported command: {type(command).__name__}.")
