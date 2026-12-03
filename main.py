"""Command-line entry point for running a ScopeIMP source file."""

import argparse
import sys

from scopeimp.runner import ScopeIMPError, run_file


def _parse_input(argument: str) -> tuple[str, int]:
    name, separator, value = argument.partition("=")
    if not separator or not value.isascii() or not value.isdecimal():
        raise argparse.ArgumentTypeError("expected NAME=NAT, for example --input n=5")
    try:
        return name, int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"Cannot convert input {name!r}: {error}") from error


def main(argv: list[str] | None = None) -> int:
    """Print the program result, returning zero on success and nonzero on error."""
    parser = argparse.ArgumentParser(description="Type-check and execute a ScopeIMP source file.")
    parser.add_argument("source", help="path to a UTF-8 ScopeIMP source file")
    parser.add_argument(
        "--input", action="append", type=_parse_input, default=[], metavar="NAME=NAT",
        help="provide a named natural-number input; repeat for multiple inputs",
    )
    arguments = parser.parse_args(argv)
    inputs: dict[str, int] = {}
    for name, value in arguments.input:
        if name in inputs:
            parser.error(f"Input {name!r} was supplied more than once.")
        inputs[name] = value

    try:
        result = run_file(arguments.source, inputs)
    except ScopeIMPError as error:
        print(error, file=sys.stderr)
        return 1
    try:
        print(result)
    except ValueError as error:
        print(f"Runtime error: Cannot display the result: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
