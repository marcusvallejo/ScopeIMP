"""Recursive descent parsing of the concrete syntax used by lexer examples.

Simple commands end in semicolons. If/else, while, and repeat use
parenthesized expressions and brace-delimited bodies. Programs and blocks
contain zero or more commands; an empty body is represented by Skip.

Expression precedence, lowest first: or, and, not, equality, ordering,
addition/subtraction, multiplication, and parenthesized expressions/literals.
Arithmetic operators associate left; comparisons cannot be chained without
parentheses. Assignment uses = or :=, while equality uses ==.
"""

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
from scopeimp.lexer import Token


class ParseError(SyntaxError):
    """A syntax error located at the token the parser could not accept."""

    def __init__(self, message: str, token: Token) -> None:
        found = "end of input" if token.type == "EOF" else repr(token.value)
        super().__init__(
            f"{message}; found {found} at line {token.line}, column {token.column}."
        )
        self.line = token.line
        self.column = token.column


class Parser:
    """Read lexer tokens and construct the existing ScopeIMP AST nodes."""

    def __init__(self, tokens: list[Token]) -> None:
        if not tokens:
            raise ParseError("Expected a token stream ending in EOF", Token("EOF", "", 1, 1))
        if tokens[-1].type != "EOF":
            last = tokens[-1]
            end = Token("EOF", "", last.line, last.column + len(last.value))
            raise ParseError("Expected an EOF token after the token stream", end)
        for token in tokens[:-1]:
            if token.type == "EOF":
                raise ParseError("Unexpected tokens after EOF", token)
        self._tokens = tokens
        self._index = 0

    @property
    def _current(self) -> Token:
        return self._tokens[self._index]

    def _match(self, token_type: str) -> bool:
        if self._current.type == token_type:
            self._index += 1
            return True
        return False

    def _expect(self, token_type: str, description: str) -> Token:
        token = self._current
        if token.type != token_type:
            raise ParseError(f"Expected {description}", token)
        self._index += 1
        return token

    def parse(self) -> Command:
        """Parse the whole program and require the final EOF token."""
        command = self._parse_commands("EOF")
        self._expect("EOF", "end of input")
        return command

    def _parse_commands(self, terminator: str) -> Command:
        commands: list[Command] = []
        while self._current.type not in (terminator, "EOF"):
            commands.append(self._parse_command())
        if not commands:
            return Skip()
        # Build a right-associated sequence without recursive list parsing.
        body = commands[-1]
        for command in reversed(commands[:-1]):
            body = Sequence(command, body)
        return body

    def _parse_block(self) -> Block:
        self._expect("LBRACE", "'{' to start a block")
        body = self._parse_commands("RBRACE")
        self._expect("RBRACE", "'}' to close the block")
        return Block(body)

    def _parse_command(self) -> Command:
        token = self._current

        if token.type in ("LET", "SHADOW"):
            self._index += 1
            name = self._expect("IDENTIFIER", "a variable name").value
            self._expect("COLON", "':' after the variable name")
            declared_type = self._current
            if declared_type.type not in ("NAT", "BOOL"):
                raise ParseError("Expected the type Nat or Bool", declared_type)
            self._index += 1
            self._expect("ASSIGN", "'=' or ':=' before the initializer")
            initializer = self._parse_expression()
            self._expect("SEMICOLON", "';' after the declaration")
            node = Let if token.type == "LET" else Shadow
            return node(name, declared_type.value, initializer)

        if self._match("IDENTIFIER"):
            self._expect("ASSIGN", "'=' or ':=' after the variable name")
            expression = self._parse_expression()
            self._expect("SEMICOLON", "';' after the assignment")
            return Assign(token.value, expression)

        if self._match("SKIP"):
            self._expect("SEMICOLON", "';' after skip")
            return Skip()

        if self._match("RETURN"):
            expression = self._parse_expression()
            self._expect("SEMICOLON", "';' after the return expression")
            return Return(expression)

        if token.type == "LBRACE":
            return self._parse_block()

        if self._match("IF"):
            self._expect("LPAREN", "'(' after if")
            condition = self._parse_expression()
            self._expect("RPAREN", "')' after the if condition")
            true_branch = self._parse_block()
            self._expect("ELSE", "else after the true branch")
            false_branch = self._parse_block()
            return If(condition, true_branch, false_branch)

        if token.type in ("WHILE", "REPEAT"):
            self._index += 1
            self._expect("LPAREN", f"'(' after {token.value}")
            expression = self._parse_expression()
            self._expect("RPAREN", f"')' after the {token.value} expression")
            body = self._parse_block()
            if token.type == "WHILE":
                return While(expression, body)
            return Repeat(expression, body)

        raise ParseError("Expected a command", token)

    def _parse_expression(self) -> Expression:
        return self._parse_or()

    def _parse_or(self) -> Expression:
        expression = self._parse_and()
        while self._match("OR"):
            expression = Or(expression, self._parse_and())
        return expression

    def _parse_and(self) -> Expression:
        expression = self._parse_not()
        while self._match("AND"):
            expression = And(expression, self._parse_not())
        return expression

    def _parse_not(self) -> Expression:
        if self._match("NOT"):
            return Not(self._parse_not())
        return self._parse_equality()

    def _parse_equality(self) -> Expression:
        expression = self._parse_ordering()
        if self._current.type in ("EQUAL", "NOT_EQUAL"):
            operator = self._current
            self._index += 1
            expression = Equal(expression, self._parse_ordering())
            if operator.type == "NOT_EQUAL":
                expression = Not(expression)
            if self._current.type in ("EQUAL", "NOT_EQUAL"):
                raise ParseError("Chained equality requires parentheses", self._current)
        return expression

    def _parse_ordering(self) -> Expression:
        expression = self._parse_addition()
        operators = ("GREATER_THAN", "LESS_THAN", "GREATER_EQUAL", "LESS_EQUAL")
        if self._current.type in operators:
            operator = self._current
            self._index += 1
            right = self._parse_addition()
            if operator.type == "GREATER_THAN":
                expression = GreaterThan(expression, right)
            elif operator.type == "LESS_THAN":
                expression = LessThan(expression, right)
            elif operator.type == "GREATER_EQUAL":
                expression = Not(LessThan(expression, right))
            else:
                expression = Not(GreaterThan(expression, right))
            if self._current.type in operators:
                raise ParseError("Chained ordering requires parentheses", self._current)
        return expression

    def _parse_addition(self) -> Expression:
        expression = self._parse_multiplication()
        while self._current.type in ("PLUS", "MINUS"):
            operator = self._current
            self._index += 1
            right = self._parse_multiplication()
            if operator.type == "PLUS":
                expression = Add(expression, right)
            else:
                expression = Subtract(expression, right)
        return expression

    def _parse_multiplication(self) -> Expression:
        expression = self._parse_primary()
        while self._match("MULTIPLY"):
            expression = Multiply(expression, self._parse_primary())
        return expression

    def _parse_primary(self) -> Expression:
        token = self._current
        if self._match("NUMBER"):
            # Small chunks preserve arbitrary-size naturals without changing
            # Python's process-wide limit on decimal string conversions.
            value = 0
            try:
                for start in range(0, len(token.value), 9):
                    digits = token.value[start:start + 9]
                    value = value * 10**len(digits) + int(digits)
            except ValueError as error:
                raise ParseError("Invalid natural-number literal", token) from error
            return Number(value)
        if self._match("TRUE"):
            return Boolean(True)
        if self._match("FALSE"):
            return Boolean(False)
        if self._match("IDENTIFIER"):
            return Variable(token.value)
        if self._match("LPAREN"):
            expression = self._parse_expression()
            self._expect("RPAREN", "')' after the parenthesized expression")
            return expression
        raise ParseError("Expected an expression", token)


def parse(tokens: list[Token]) -> Command:
    """Convert the complete token sequence produced by tokenize into an AST."""
    return Parser(tokens).parse()
