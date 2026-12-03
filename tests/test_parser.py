"""AST construction, precedence, syntax errors, and pipeline integration."""

import unittest

from scopeimp.ast_nodes import (
    Add,
    And,
    Assign,
    Block,
    Boolean,
    Equal,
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
from scopeimp.environment import Environment
from scopeimp.interpreter import evaluate_expression, execute_command
from scopeimp.lexer import LexerError, Token, tokenize
from scopeimp.parser import ParseError, Parser, parse
from scopeimp.type_checker import check_command


class ParserTests(unittest.TestCase):
    def test_natural_literals(self) -> None:
        for source, value in (("0", 0), ("42", 42), ("0007", 7)):
            with self.subTest(source=source):
                self.assertEqual(parse(tokenize(f"return {source};")), Return(Number(value)))

    def test_large_natural_literal(self) -> None:
        command = parse(tokenize("return 1" + "0" * 5000 + ";"))
        self.assertEqual(command.expression.value, 10**5000)

    def test_boolean_literals_remain_booleans(self) -> None:
        for source, value in (("true", True), ("false", False)):
            with self.subTest(source=source):
                command = parse(tokenize(f"return {source};"))
                self.assertEqual(command, Return(Boolean(value)))
                self.assertIs(type(command.expression.value), bool)

    def test_variable_reference(self) -> None:
        self.assertEqual(parse(tokenize("return counter2;")), Return(Variable("counter2")))

    def test_arithmetic_operators(self) -> None:
        for symbol, node in (("+", Add), ("-", Subtract), ("*", Multiply)):
            with self.subTest(symbol=symbol):
                self.assertEqual(
                    parse(tokenize(f"return 7 {symbol} 2;")),
                    Return(node(Number(7), Number(2))),
                )

    def test_multiplication_precedes_addition_and_subtraction(self) -> None:
        self.assertEqual(
            parse(tokenize("return 2 + 3 * 4 - 5;")),
            Return(Subtract(Add(Number(2), Multiply(Number(3), Number(4))), Number(5))),
        )

    def test_arithmetic_is_left_associative(self) -> None:
        self.assertEqual(
            parse(tokenize("return 10 - 3 - 2;")),
            Return(Subtract(Subtract(Number(10), Number(3)), Number(2))),
        )
        self.assertEqual(
            parse(tokenize("return 1 + 2 - 3 + 4;")),
            Return(Add(Subtract(Add(Number(1), Number(2)), Number(3)), Number(4))),
        )

    def test_parentheses_override_arithmetic_precedence(self) -> None:
        self.assertEqual(
            parse(tokenize("return (2 + 3) * (4 - 1);")),
            Return(Multiply(Add(Number(2), Number(3)), Subtract(Number(4), Number(1)))),
        )

    def test_comparison_operators_use_existing_ast_nodes(self) -> None:
        cases = (
            (">", GreaterThan(Number(2), Number(3))),
            ("<", LessThan(Number(2), Number(3))),
            ("==", Equal(Number(2), Number(3))),
            ("!=", Not(Equal(Number(2), Number(3)))),
            (">=", Not(LessThan(Number(2), Number(3)))),
            ("<=", Not(GreaterThan(Number(2), Number(3)))),
        )
        for symbol, expression in cases:
            with self.subTest(symbol=symbol):
                self.assertEqual(parse(tokenize(f"return 2 {symbol} 3;")), Return(expression))

    def test_arithmetic_precedes_ordering_and_equality(self) -> None:
        self.assertEqual(
            parse(tokenize("return 1 + 2 < 4 == true;")),
            Return(Equal(LessThan(Add(Number(1), Number(2)), Number(4)), Boolean(True))),
        )

    def test_boolean_precedence_not_then_and_then_or(self) -> None:
        self.assertEqual(
            parse(tokenize("return not true or false and true;")),
            Return(Or(Not(Boolean(True)), And(Boolean(False), Boolean(True)))),
        )

    def test_not_applies_to_comparison_before_and_or(self) -> None:
        self.assertEqual(
            parse(tokenize("return not x == 1 and x > 0 or false;")),
            Return(Or(
                And(Not(Equal(Variable("x"), Number(1))), GreaterThan(Variable("x"), Number(0))),
                Boolean(False),
            )),
        )

    def test_boolean_parentheses_and_nested_not(self) -> None:
        self.assertEqual(
            parse(tokenize("return (true or false) and not not (1 == 2);")),
            Return(And(
                Or(Boolean(True), Boolean(False)),
                Not(Not(Equal(Number(1), Number(2)))),
            )),
        )

    def test_deeply_nested_expression(self) -> None:
        self.assertEqual(
            parse(tokenize("return ((x + 2) * (3 - (1 + 1)));")),
            Return(Multiply(
                Add(Variable("x"), Number(2)),
                Subtract(Number(3), Add(Number(1), Number(1))),
            )),
        )

    def test_let_declarations(self) -> None:
        self.assertEqual(
            parse(tokenize("let x: Nat = 1 + 2;")),
            Let("x", "Nat", Add(Number(1), Number(2))),
        )
        self.assertEqual(parse(tokenize("let flag: Bool = true;")), Let("flag", "Bool", Boolean(True)))

    def test_shadow_declaration(self) -> None:
        self.assertEqual(
            parse(tokenize("shadow x: Bool = x == 1;")),
            Shadow("x", "Bool", Equal(Variable("x"), Number(1))),
        )

    def test_assignment_spellings(self) -> None:
        for symbol in ("=", ":="):
            with self.subTest(symbol=symbol):
                self.assertEqual(
                    parse(tokenize(f"x {symbol} x + 1;")),
                    Assign("x", Add(Variable("x"), Number(1))),
                )
                self.assertEqual(
                    parse(tokenize(f"let x: Nat {symbol} 1;")),
                    Let("x", "Nat", Number(1)),
                )

    def test_assignment_and_equality_are_distinct(self) -> None:
        self.assertEqual(
            parse(tokenize("flag = x == 1;")),
            Assign("flag", Equal(Variable("x"), Number(1))),
        )
        for source in ("x == 1;", "let x: Nat == 1;", "return x = 1;"):
            with self.subTest(source=source):
                with self.assertRaises(ParseError):
                    parse(tokenize(source))

    def test_sequence_preserves_order(self) -> None:
        self.assertEqual(
            parse(tokenize("let x: Nat = 1; x = x + 1; return x;")),
            Sequence(
                Let("x", "Nat", Number(1)),
                Sequence(Assign("x", Add(Variable("x"), Number(1))), Return(Variable("x"))),
            ),
        )

    def test_skip(self) -> None:
        self.assertEqual(parse(tokenize("skip;")), Skip())

    def test_empty_program_and_empty_block(self) -> None:
        self.assertEqual(parse(tokenize("")), Skip())
        self.assertEqual(parse(tokenize("# only a comment\n")), Skip())
        self.assertEqual(parse(tokenize("{}")), Block(Skip()))

    def test_nested_blocks_and_shadowing(self) -> None:
        self.assertEqual(
            parse(tokenize("{let x: Nat = 1; {shadow x: Bool = true; skip;} return x;}")),
            Block(Sequence(
                Let("x", "Nat", Number(1)),
                Sequence(
                    Block(Sequence(Shadow("x", "Bool", Boolean(True)), Skip())),
                    Return(Variable("x")),
                ),
            )),
        )

    def test_if_else(self) -> None:
        self.assertEqual(
            parse(tokenize("if (x > 0) {return x;} else {return 0;}")),
            If(GreaterThan(Variable("x"), Number(0)), Block(Return(Variable("x"))), Block(Return(Number(0)))),
        )

    def test_nested_if_else_matches_correct_branches(self) -> None:
        self.assertEqual(
            parse(tokenize("if (true) {if (false) {skip;} else {return 1;}} else {return 2;}")),
            If(Boolean(True), Block(If(
                Boolean(False), Block(Skip()), Block(Return(Number(1))),
            )), Block(Return(Number(2)))),
        )

    def test_while_loop(self) -> None:
        self.assertEqual(
            parse(tokenize("while (x > 0) {x := x - 1;}")),
            While(GreaterThan(Variable("x"), Number(0)), Block(
                Assign("x", Subtract(Variable("x"), Number(1)))
            )),
        )

    def test_repeat_loop_with_expression_count(self) -> None:
        self.assertEqual(
            parse(tokenize("repeat (n + 2) {skip;}")),
            Repeat(Add(Variable("n"), Number(2)), Block(Skip())),
        )

    def test_nested_loop_bodies(self) -> None:
        self.assertEqual(
            parse(tokenize("repeat (2) {while (flag) {return 1;}}")),
            Repeat(Number(2), Block(While(Variable("flag"), Block(Return(Number(1)))))),
        )

    def test_comments_and_whitespace(self) -> None:
        self.assertEqual(
            parse(tokenize("# heading\r\n let\tx : Nat = 1; # trailing\nreturn x;")),
            Sequence(Let("x", "Nat", Number(1)), Return(Variable("x"))),
        )

    def test_input_token_list_is_not_modified(self) -> None:
        tokens = tokenize("skip; return 1;")
        original = tokens.copy()
        self.assertEqual(Parser(tokens).parse(), Sequence(Skip(), Return(Number(1))))
        self.assertEqual(tokens, original)

    def test_long_sequence_is_parsed_without_recursive_list_processing(self) -> None:
        command = parse(tokenize("skip;" * 2000))
        count = 1
        while isinstance(command, Sequence):
            self.assertEqual(command.first, Skip())
            command = command.second
            count += 1
        self.assertEqual(command, Skip())
        self.assertEqual(count, 2000)

    def test_missing_semicolons_are_rejected(self) -> None:
        for source in ("skip", "return 1", "let x: Nat = 1", "shadow x: Nat = 1", "x = 1", "{skip}"):
            with self.subTest(source=source):
                with self.assertRaisesRegex(ParseError, "Expected ';'"):
                    parse(tokenize(source))

    def test_malformed_declarations(self) -> None:
        for source in (
            "let : Nat = 1;", "let if: Nat = 1;", "let x Nat = 1;",
            "let x: nat = 1;", "let x: Unknown = 1;", "let x: Nat 1;",
            "let x: Nat = ;", "shadow x = 1;", "shadow x: Bool = ;",
        ):
            with self.subTest(source=source):
                with self.assertRaises(ParseError):
                    parse(tokenize(source))

    def test_malformed_if_statements(self) -> None:
        for source in (
            "if true {skip;} else {skip;}",
            "if (true {skip;} else {skip;}",
            "if () {skip;} else {skip;}",
            "if (true) skip; else {skip;}",
            "if (true) {skip;}",
            "if (true) {skip;} else skip;",
            "else {skip;}",
        ):
            with self.subTest(source=source):
                with self.assertRaises(ParseError):
                    parse(tokenize(source))

    def test_malformed_loops(self) -> None:
        for keyword, expression in (("while", "true"), ("repeat", "3")):
            for source in (
                f"{keyword} {expression} {{skip;}}",
                f"{keyword} ({expression} {{skip;}}",
                f"{keyword} () {{skip;}}",
                f"{keyword} ({expression}) skip;",
                f"{keyword} ({expression}) {{skip;",
            ):
                with self.subTest(source=source):
                    with self.assertRaises(ParseError):
                        parse(tokenize(source))

    def test_unmatched_braces_and_parentheses(self) -> None:
        for source in ("{", "{skip;", "}", "{skip;}}", "return (1 + 2;", "return 1);", "return ();"):
            with self.subTest(source=source):
                with self.assertRaises(ParseError):
                    parse(tokenize(source))

    def test_invalid_expressions(self) -> None:
        for source in (
            "return ;", "return 1 + ;", "return * 1;", "return 1 2;",
            "return true and;", "return not;", "return 1 ==;",
            "return 1 + * 2;", "return x := 1;", "return let x: Nat = 1;",
            "return -1;", "return +1;", "return 1(2);",
        ):
            with self.subTest(source=source):
                with self.assertRaises(ParseError):
                    parse(tokenize(source))

    def test_comparison_chaining_is_not_implicitly_introduced(self) -> None:
        for source in ("return 1 < 2 < 3;", "return 3 >= 2 > 1;", "return true == false != true;"):
            with self.subTest(source=source):
                with self.assertRaisesRegex(ParseError, "Chained"):
                    parse(tokenize(source))
        self.assertEqual(
            parse(tokenize("return (true == false) == true;")),
            Return(Equal(Equal(Boolean(True), Boolean(False)), Boolean(True))),
        )

    def test_trailing_garbage_and_expression_statements_are_rejected(self) -> None:
        for source in ("return 1; 2;", "skip;;", "x + 1;", "1 + 2;", "return 1; else {}"):
            with self.subTest(source=source):
                with self.assertRaises(ParseError):
                    parse(tokenize(source))

    def test_syntax_errors_include_line_and_column(self) -> None:
        with self.assertRaisesRegex(ParseError, "Expected an expression.*line 2, column 10") as caught:
            parse(tokenize("let x: Nat = 1;\n  return ;"))
        # The error points at ';', after the return keyword.
        self.assertEqual(caught.exception.line, 2)
        self.assertEqual(caught.exception.column, 10)
        self.assertIsInstance(caught.exception, SyntaxError)

    def test_unexpected_eof_is_a_located_syntax_error(self) -> None:
        with self.assertRaisesRegex(ParseError, "Expected ';'.*end of input.*line 1, column 9") as caught:
            parse(tokenize("return 1"))
        self.assertEqual(caught.exception.column, 9)

    def test_token_stream_must_have_one_final_eof(self) -> None:
        for tokens in (
            [],
            tokenize("skip;")[:-1],
            [Token("EOF", "", 1, 1), Token("SKIP", "skip", 1, 2), Token("EOF", "", 1, 6)],
        ):
            with self.subTest(tokens=tokens):
                with self.assertRaisesRegex(ParseError, "EOF"):
                    parse(tokens)

    def test_parsing_leaves_type_rules_to_type_checker(self) -> None:
        for source in (
            "let x: Nat = true;", "return false;", "repeat (true) {skip;}",
            "if (1) {skip;} else {skip;}", "return 1 + false;",
        ):
            with self.subTest(source=source):
                command = parse(tokenize(source))
                with self.assertRaises(TypeError):
                    check_command(command)

    def test_lexer_errors_still_propagate_before_parsing(self) -> None:
        with self.assertRaises(LexerError):
            parse(tokenize("return @;"))

    def test_complete_pipeline_with_all_control_constructs(self) -> None:
        source = """let x: Nat = 0;
let flag: Bool = true;
repeat (3) { x := x + 2; }
while (x > 4) { x = x - 1; }
{
    shadow x: Bool = x == 4;
    if (not false and x or false) { skip; }
    else { flag = false; }
}
if (flag) { return x; } else { return 0; }
"""
        command = parse(tokenize(source))
        check_command(command)
        runtime = Environment()
        self.assertEqual(execute_command(command, runtime), 4)
        self.assertEqual(runtime.lookup("x"), 4)
        self.assertIs(runtime.lookup("flag"), True)
        with self.assertRaises(RuntimeError):
            runtime.pop_scope()

    def test_desugared_comparisons_have_correct_runtime_results(self) -> None:
        for source, expected in (
            ("1 != 2", True), ("2 != 2", False),
            ("1 <= 2", True), ("2 <= 2", True), ("3 <= 2", False),
            ("3 >= 2", True), ("2 >= 2", True), ("1 >= 2", False),
            ("true != false", True),
        ):
            with self.subTest(source=source):
                command = parse(tokenize(f"let result: Bool = {source};"))
                check_command(command)
                self.assertIs(evaluate_expression(command.initializer, Environment()), expected)

    def test_parsed_subtraction_saturates_and_respects_associativity(self) -> None:
        command = parse(tokenize("return 2 - 5 + 3;"))
        check_command(command)
        self.assertEqual(execute_command(command, Environment()), 3)


if __name__ == "__main__":
    unittest.main()
