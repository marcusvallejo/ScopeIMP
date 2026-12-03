"""Run ScopeIMP source through lexing, parsing, type checking, and execution."""

from collections.abc import Mapping
from pathlib import Path

from scopeimp.environment import Environment
from scopeimp.interpreter import execute_command
from scopeimp.lexer import LexerError, tokenize
from scopeimp.parser import ParseError, parse
from scopeimp.type_checker import TypeEnvironment, check_command


class ScopeIMPError(Exception):
    """A user-facing failure labelled with its pipeline stage."""

    def __init__(self, stage: str, message: str) -> None:
        super().__init__(f"{stage.capitalize()} error: {message}")
        self.stage = stage
        self.message = message


def run_source(source: str, inputs: Mapping[str, int] | None = None) -> int:
    """Check and execute source, returning the program's natural-number result.

    Inputs are named global Nat bindings, e.g. {"x": 3, "y": 4}. Names must
    be non-keyword ScopeIMP identifiers; values must be non-negative ints,
    excluding bool. Each call creates fresh type and runtime environments.
    All pipeline failures are reported as ScopeIMPError with their cause.
    """
    if not isinstance(source, str):
        raise ScopeIMPError("input", "Source must be a string.")
    if inputs is not None and not isinstance(inputs, Mapping):
        raise ScopeIMPError("input", "Inputs must be a mapping of variable names to natural numbers.")
    bindings = dict(inputs) if inputs is not None else {}
    for name, value in bindings.items():
        if not isinstance(name, str):
            raise ScopeIMPError("input", "Input names must be ScopeIMP identifiers.")
        try:
            name_tokens = tokenize(name)
        except LexerError as error:
            raise ScopeIMPError("input", f"Invalid input name {name!r}: {error}") from error
        if (
            len(name_tokens) != 2
            or name_tokens[0].type != "IDENTIFIER"
            or name_tokens[0].value != name
        ):
            raise ScopeIMPError("input", f"Input name {name!r} must be a non-keyword ScopeIMP identifier.")
        if type(value) is not int or value < 0:
            raise ScopeIMPError("input", f"Input {name!r} must be a non-negative integer, excluding bool.")

    try:
        program = parse(tokenize(source))
    except (LexerError, ParseError) as error:
        raise ScopeIMPError("syntax", str(error)) from error
    except RecursionError as error:
        raise ScopeIMPError("syntax", "Program nesting exceeds the parser's recursion limit.") from error

    type_environment = TypeEnvironment()
    for name in bindings:
        type_environment.declare(name, "Nat")
    try:
        check_command(program, type_environment)
    except (TypeError, NameError, ValueError, RuntimeError) as error:
        raise ScopeIMPError("type", str(error)) from error

    # Runtime bindings are created only after the whole AST passes checking.
    environment = Environment()
    for name, value in bindings.items():
        environment.declare(name, value)
    try:
        result = execute_command(program, environment)
    except (TypeError, NameError, ValueError, RuntimeError) as error:
        raise ScopeIMPError("runtime", str(error)) from error

    if result is None:
        raise ScopeIMPError("runtime", "Program finished without returning a Nat value.")
    if type(result) is not int or result < 0:
        raise ScopeIMPError("runtime", "Program must return a non-negative integer, excluding bool.")
    return result


def run_file(path: str | Path, inputs: Mapping[str, int] | None = None) -> int:
    """Read a UTF-8 source file (with or without a BOM) and run it."""
    path = Path(path)
    try:
        source = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        raise ScopeIMPError("file", f"Cannot read {path}: {error}") from error
    try:
        return run_source(source, inputs)
    except ScopeIMPError as error:
        raise ScopeIMPError(error.stage, f"{path}: {error.message}") from error
