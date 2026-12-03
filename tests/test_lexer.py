"""Token categories, maximal operator matching, and source positions."""

import unittest

from scopeimp.lexer import LexerError, Token, tokenize


class LexerTests(unittest.TestCase):
    def test_command_keywords(self) -> None:
        tokens = tokenize("let shadow if else while repeat return skip")
        self.assertEqual(
            [token.type for token in tokens],
            ["LET", "SHADOW", "IF", "ELSE", "WHILE", "REPEAT", "RETURN", "SKIP", "EOF"],
        )
        self.assertEqual(
            [token.value for token in tokens[:-1]],
            ["let", "shadow", "if", "else", "while", "repeat", "return", "skip"],
        )

    def test_type_names_and_boolean_literals(self) -> None:
        tokens = tokenize("Nat Bool true false")
        self.assertEqual(
            [(token.type, token.value) for token in tokens],
            [("NAT", "Nat"), ("BOOL", "Bool"), ("TRUE", "true"), ("FALSE", "false"), ("EOF", "")],
        )

    def test_word_boolean_operators(self) -> None:
        tokens = tokenize("not false and true or flag")
        self.assertEqual(
            [token.type for token in tokens],
            ["NOT", "FALSE", "AND", "TRUE", "OR", "IDENTIFIER", "EOF"],
        )

    def test_identifiers(self) -> None:
        names = ["x", "counter", "x1", "_", "_value", "MixedCase_42"]
        tokens = tokenize(" ".join(names))
        self.assertEqual([token.type for token in tokens[:-1]], ["IDENTIFIER"] * len(names))
        self.assertEqual([token.value for token in tokens[:-1]], names)

    def test_keywords_only_match_whole_identifiers(self) -> None:
        names = ["letter", "shadowed", "if_else", "while2", "NatValue", "Bool_flag", "trueValue", "android", "origin", "nothing"]
        tokens = tokenize(" ".join(names))
        self.assertEqual([token.type for token in tokens[:-1]], ["IDENTIFIER"] * len(names))
        self.assertEqual([token.value for token in tokens[:-1]], names)

    def test_keywords_are_case_sensitive(self) -> None:
        names = ["Let", "IF", "nat", "bool", "True", "False", "AND"]
        self.assertEqual(
            [token.type for token in tokenize(" ".join(names))[:-1]],
            ["IDENTIFIER"] * len(names),
        )

    def test_natural_number_literals_preserve_spelling(self) -> None:
        values = ["0", "1", "42", "0007", "9" * 5000]
        tokens = tokenize(" ".join(values))
        self.assertEqual([token.type for token in tokens[:-1]], ["NUMBER"] * len(values))
        self.assertEqual([token.value for token in tokens[:-1]], values)

    def test_minus_is_separate_from_number(self) -> None:
        self.assertEqual(
            [(token.type, token.value) for token in tokenize("-3")],
            [("MINUS", "-"), ("NUMBER", "3"), ("EOF", "")],
        )

    def test_arithmetic_and_comparison_operators(self) -> None:
        symbols = [
            ("+", "PLUS"), ("-", "MINUS"), ("*", "MULTIPLY"),
            (">", "GREATER_THAN"), ("<", "LESS_THAN"),
            ("==", "EQUAL"), ("!=", "NOT_EQUAL"),
            (">=", "GREATER_EQUAL"), ("<=", "LESS_EQUAL"),
        ]
        for symbol, expected_type in symbols:
            with self.subTest(symbol=symbol):
                self.assertEqual(tokenize(symbol), [
                    Token(expected_type, symbol, 1, 1),
                    Token("EOF", "", 1, len(symbol) + 1),
                ])

    def test_multicharacter_operators_take_precedence_over_prefixes(self) -> None:
        tokens = tokenize("x==1!=2<=3>=4;x:=5;x=6;")
        self.assertEqual(
            [(token.type, token.value) for token in tokens[:-1]],
            [
                ("IDENTIFIER", "x"), ("EQUAL", "=="), ("NUMBER", "1"),
                ("NOT_EQUAL", "!="), ("NUMBER", "2"),
                ("LESS_EQUAL", "<="), ("NUMBER", "3"),
                ("GREATER_EQUAL", ">="), ("NUMBER", "4"), ("SEMICOLON", ";"),
                ("IDENTIFIER", "x"), ("ASSIGN", ":="), ("NUMBER", "5"), ("SEMICOLON", ";"),
                ("IDENTIFIER", "x"), ("ASSIGN", "="), ("NUMBER", "6"), ("SEMICOLON", ";"),
            ],
        )

    def test_punctuation_and_assignment(self) -> None:
        tokens = tokenize("{}():;=:=")
        self.assertEqual(
            [token.type for token in tokens],
            ["LBRACE", "RBRACE", "LPAREN", "RPAREN", "COLON", "SEMICOLON", "ASSIGN", "ASSIGN", "EOF"],
        )

    def test_compact_declaration(self) -> None:
        self.assertEqual(tokenize("let x:Nat=12;"), [
            Token("LET", "let", 1, 1),
            Token("IDENTIFIER", "x", 1, 5),
            Token("COLON", ":", 1, 6),
            Token("NAT", "Nat", 1, 7),
            Token("ASSIGN", "=", 1, 10),
            Token("NUMBER", "12", 1, 11),
            Token("SEMICOLON", ";", 1, 13),
            Token("EOF", "", 1, 14),
        ])

    def test_line_and_column_positions(self) -> None:
        self.assertEqual(tokenize("let x: Nat = 12;\n  return x;"), [
            Token("LET", "let", 1, 1),
            Token("IDENTIFIER", "x", 1, 5),
            Token("COLON", ":", 1, 6),
            Token("NAT", "Nat", 1, 8),
            Token("ASSIGN", "=", 1, 12),
            Token("NUMBER", "12", 1, 14),
            Token("SEMICOLON", ";", 1, 16),
            Token("RETURN", "return", 2, 3),
            Token("IDENTIFIER", "x", 2, 10),
            Token("SEMICOLON", ";", 2, 11),
            Token("EOF", "", 2, 12),
        ])

    def test_horizontal_whitespace_and_tabs(self) -> None:
        self.assertEqual(tokenize(" \t\f\vskip\t; "), [
            Token("SKIP", "skip", 1, 5),
            Token("SEMICOLON", ";", 1, 10),
            Token("EOF", "", 1, 12),
        ])

    def test_windows_unix_and_carriage_return_newlines(self) -> None:
        self.assertEqual(tokenize("skip;\r\nreturn 1;\rskip;\n"), [
            Token("SKIP", "skip", 1, 1), Token("SEMICOLON", ";", 1, 5),
            Token("RETURN", "return", 2, 1), Token("NUMBER", "1", 2, 8),
            Token("SEMICOLON", ";", 2, 9),
            Token("SKIP", "skip", 3, 1), Token("SEMICOLON", ";", 3, 5),
            Token("EOF", "", 4, 1),
        ])

    def test_empty_input_has_only_eof(self) -> None:
        self.assertEqual(tokenize(""), [Token("EOF", "", 1, 1)])

    def test_whitespace_only_input(self) -> None:
        self.assertEqual(tokenize(" \t\n\n  "), [Token("EOF", "", 3, 3)])

    def test_hash_line_comments(self) -> None:
        tokens = tokenize("# heading\nlet x: Nat = 1; # trailing @ && /\nreturn x;")
        self.assertEqual(
            [token.type for token in tokens],
            ["LET", "IDENTIFIER", "COLON", "NAT", "ASSIGN", "NUMBER", "SEMICOLON", "RETURN", "IDENTIFIER", "SEMICOLON", "EOF"],
        )
        self.assertEqual(tokens[0], Token("LET", "let", 2, 1))
        self.assertEqual(tokens[7], Token("RETURN", "return", 3, 1))

    def test_comment_without_final_newline(self) -> None:
        self.assertEqual(tokenize("# ignored"), [Token("EOF", "", 1, 10)])
        self.assertEqual(tokenize("skip;# ignored")[-1], Token("EOF", "", 1, 15))

    def test_comment_ends_at_each_supported_newline(self) -> None:
        for newline in ("\n", "\r\n", "\r"):
            with self.subTest(newline=repr(newline)):
                tokens = tokenize("skip#comment" + newline + "return")
                self.assertEqual(tokens[1], Token("RETURN", "return", 2, 1))

    def test_invalid_characters_report_positions(self) -> None:
        with self.assertRaisesRegex(LexerError, "Unexpected character '@' at line 2, column 3") as caught:
            tokenize("skip;\n  @")
        self.assertEqual(caught.exception.line, 2)
        self.assertEqual(caught.exception.column, 3)
        self.assertIsInstance(caught.exception, SyntaxError)

    def test_symbolic_boolean_operators_are_invalid_in_word_syntax(self) -> None:
        for source in ("!true", "true && false", "true || false", "&", "|"):
            with self.subTest(source=source):
                with self.assertRaises(LexerError):
                    tokenize(source)

    def test_unsupported_input_is_not_silently_skipped(self) -> None:
        for source in ("/", "// comment", '"text"', "1.5", "x, y", "x % 2", "café", "\x00"):
            with self.subTest(source=source):
                with self.assertRaises(LexerError):
                    tokenize(source)

    def test_multicharacter_symbols_advance_columns_correctly(self) -> None:
        self.assertEqual(tokenize("a!=b:=2"), [
            Token("IDENTIFIER", "a", 1, 1),
            Token("NOT_EQUAL", "!=", 1, 2),
            Token("IDENTIFIER", "b", 1, 4),
            Token("ASSIGN", ":=", 1, 5),
            Token("NUMBER", "2", 1, 7),
            Token("EOF", "", 1, 8),
        ])

    def test_source_example_covers_language_constructs(self) -> None:
        source = """let x: Nat = 2;
let flag: Bool = true;
while (x > 0) {
    shadow flag: Bool = not false;
    if (flag and x != 1 or false) { x := x - 1; }
    else { skip; }
}
repeat (3) { x = x + 2 * (1 + 1); }
return x;
"""
        tokens = tokenize(source)
        self.assertEqual(tokens[0], Token("LET", "let", 1, 1))
        self.assertEqual(tokens[-1], Token("EOF", "", 10, 1))
        types = {token.type for token in tokens}
        self.assertTrue({
            "LET", "SHADOW", "IF", "ELSE", "WHILE", "REPEAT", "RETURN", "SKIP",
            "NAT", "BOOL", "TRUE", "FALSE", "AND", "OR", "NOT", "NOT_EQUAL",
            "GREATER_THAN", "PLUS", "MINUS", "MULTIPLY", "ASSIGN", "NUMBER", "IDENTIFIER",
            "LBRACE", "RBRACE", "LPAREN", "RPAREN", "COLON", "SEMICOLON", "EOF",
        }.issubset(types))

    def test_each_call_starts_with_fresh_positions(self) -> None:
        tokenize("\n\nreturn 42;")
        self.assertEqual(tokenize("skip"), [Token("SKIP", "skip", 1, 1), Token("EOF", "", 1, 5)])


if __name__ == "__main__":
    unittest.main()
