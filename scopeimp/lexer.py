"""Convert ScopeIMP source into tokens without parsing or evaluating it.

Keywords are case-sensitive: types are Nat/Bool, Boolean literals are
true/false, and Boolean operators are and/or/not. A # starts a line comment.
Identifiers use ASCII letters, digits, and underscores, starting with a
letter or underscore. Both = and := are recognized as assignment tokens.
Token values retain their source spelling, including number literals.
"""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Token:
    """A token's category, source text, and one-based starting position."""

    type: str
    value: str
    line: int
    column: int


class LexerError(SyntaxError):
    """An invalid source character with its line and column."""

    def __init__(self, character: str, line: int, column: int) -> None:
        super().__init__(
            f"Unexpected character {character!r} at line {line}, column {column}."
        )
        self.line = line
        self.column = column


_KEYWORDS = {
    "let": "LET",
    "shadow": "SHADOW",
    "if": "IF",
    "else": "ELSE",
    "while": "WHILE",
    "repeat": "REPEAT",
    "return": "RETURN",
    "skip": "SKIP",
    "Nat": "NAT",
    "Bool": "BOOL",
    "true": "TRUE",
    "false": "FALSE",
    "and": "AND",
    "or": "OR",
    "not": "NOT",
}

_SYMBOLS = {
    "==": "EQUAL",
    "!=": "NOT_EQUAL",
    ">=": "GREATER_EQUAL",
    "<=": "LESS_EQUAL",
    ":=": "ASSIGN",
    "+": "PLUS",
    "-": "MINUS",
    "*": "MULTIPLY",
    ">": "GREATER_THAN",
    "<": "LESS_THAN",
    "=": "ASSIGN",
    "{": "LBRACE",
    "}": "RBRACE",
    "(": "LPAREN",
    ")": "RPAREN",
    ":": "COLON",
    ";": "SEMICOLON",
}

_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_NUMBER = re.compile(r"[0-9]+")


def tokenize(source: str) -> list[Token]:
    """Scan left to right, returning tokens followed by an EOF token.

    Whitespace and # line comments are discarded. LF, CRLF, and CR count
    as newlines; a tab counts as one column. Invalid characters raise
    LexerError immediately. Operator precedence and syntax belong to the
    parser, including whether a minus can occur before a number.
    """
    tokens: list[Token] = []
    index = 0
    line = 1
    column = 1

    while index < len(source):
        character = source[index]

        if character in " \t\f\v":
            index += 1
            column += 1
            continue

        if character in "\r\n":
            index += 2 if source.startswith("\r\n", index) else 1
            line += 1
            column = 1
            continue

        if character == "#":
            while index < len(source) and source[index] not in "\r\n":
                index += 1
                column += 1
            continue

        match = _IDENTIFIER.match(source, index)
        if match is not None:
            value = match.group()
            tokens.append(Token(_KEYWORDS.get(value, "IDENTIFIER"), value, line, column))
            index = match.end()
            column += len(value)
            continue

        match = _NUMBER.match(source, index)
        if match is not None:
            value = match.group()
            tokens.append(Token("NUMBER", value, line, column))
            index = match.end()
            column += len(value)
            continue

        # Prefer a two-character symbol before its one-character prefix.
        symbol = source[index:index + 2]
        if symbol not in _SYMBOLS:
            symbol = character
        if symbol in _SYMBOLS:
            tokens.append(Token(_SYMBOLS[symbol], symbol, line, column))
            index += len(symbol)
            column += len(symbol)
            continue

        raise LexerError(character, line, column)

    tokens.append(Token("EOF", "", line, column))
    return tokens
