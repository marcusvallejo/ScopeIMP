"""Dataclass definitions for the ScopeIMP abstract syntax tree."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Expression:
    """Base class for expressions that produce values."""


@dataclass
class Number(Expression):
    value: int


@dataclass
class Boolean(Expression):
    value: bool


@dataclass
class Variable(Expression):
    name: str


@dataclass
class Add(Expression):
    left: Expression
    right: Expression


@dataclass
class Subtract(Expression):
    left: Expression
    right: Expression


@dataclass
class Multiply(Expression):
    left: Expression
    right: Expression


@dataclass
class GreaterThan(Expression):
    left: Expression
    right: Expression


@dataclass
class LessThan(Expression):
    left: Expression
    right: Expression


@dataclass
class Equal(Expression):
    left: Expression
    right: Expression


@dataclass
class And(Expression):
    left: Expression
    right: Expression


@dataclass
class Or(Expression):
    left: Expression
    right: Expression


@dataclass
class Not(Expression):
    operand: Expression


@dataclass
class Command:
    """Base class for commands that describe program actions."""


@dataclass
class Skip(Command):
    """A command that performs no action."""


@dataclass
class Let(Command):
    """Declare a variable with a type name and an initial value."""

    name: str
    declared_type: str
    initializer: Expression


@dataclass
class Shadow(Command):
    """Declare a variable that shadows an existing binding."""

    name: str
    declared_type: str
    initializer: Expression


@dataclass
class Assign(Command):
    name: str
    expression: Expression


@dataclass
class Sequence(Command):
    """Two commands in execution order."""

    first: Command
    second: Command


@dataclass
class Block(Command):
    """A command body enclosed in a scope."""

    body: Command


@dataclass
class If(Command):
    condition: Expression
    true_branch: Command
    false_branch: Command


@dataclass
class While(Command):
    condition: Expression
    body: Command


@dataclass
class Repeat(Command):
    count: Expression
    body: Command


@dataclass
class Return(Command):
    expression: Expression
