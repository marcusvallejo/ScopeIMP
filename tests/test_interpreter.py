"""Tests for expression evaluation, runtime operands, and short-circuiting."""

import unittest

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
    Skip,
    Subtract,
    Variable,
)
from scopeimp.environment import Environment
from scopeimp.interpreter import evaluate_expression


class ExpressionEvaluationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Environment()

    def test_natural_number_literals(self) -> None:
        for value in (0, 1, 42, 10**100):
            with self.subTest(value=value):
                result = evaluate_expression(Number(value), self.env)
                self.assertEqual(result, value)
                self.assertIs(type(result), int)

    def test_boolean_literals(self) -> None:
        for value in (True, False):
            with self.subTest(value=value):
                self.assertIs(evaluate_expression(Boolean(value), self.env), value)

    def test_variable_lookup_preserves_value_and_type(self) -> None:
        for name, value in (("zero", 0), ("number", 7), ("yes", True), ("no", False)):
            with self.subTest(name=name):
                self.env.declare(name, value)
                result = evaluate_expression(Variable(name), self.env)
                self.assertEqual(result, value)
                self.assertIs(type(result), type(value))

    def test_variable_lookup_uses_nearest_binding(self) -> None:
        self.env.declare("x", 1)
        self.env.push_scope()
        self.env.shadow("x", 2)
        self.env.push_scope()
        self.assertEqual(evaluate_expression(Variable("x"), self.env), 2)
        self.env.pop_scope()
        self.env.pop_scope()
        self.assertEqual(evaluate_expression(Variable("x"), self.env), 1)

    def test_undefined_variable_raises_name_error(self) -> None:
        with self.assertRaisesRegex(NameError, "Undefined variable.*missing"):
            evaluate_expression(Variable("missing"), self.env)

    def test_addition(self) -> None:
        self.assertEqual(evaluate_expression(Add(Number(2), Number(3)), self.env), 5)
        self.assertEqual(evaluate_expression(Add(Number(0), Number(0)), self.env), 0)

    def test_saturating_subtraction(self) -> None:
        for left, right, expected in ((7, 3, 4), (3, 7, 0), (3, 3, 0), (0, 0, 0)):
            with self.subTest(left=left, right=right):
                result = evaluate_expression(Subtract(Number(left), Number(right)), self.env)
                self.assertEqual(result, expected)
                self.assertIs(type(result), int)

    def test_multiplication(self) -> None:
        self.assertEqual(evaluate_expression(Multiply(Number(3), Number(4)), self.env), 12)
        self.assertEqual(evaluate_expression(Multiply(Number(3), Number(0)), self.env), 0)

    def test_greater_than(self) -> None:
        for left, right, expected in ((3, 2, True), (2, 3, False), (2, 2, False)):
            with self.subTest(left=left, right=right):
                result = evaluate_expression(GreaterThan(Number(left), Number(right)), self.env)
                self.assertIs(result, expected)

    def test_less_than(self) -> None:
        for left, right, expected in ((2, 3, True), (3, 2, False), (2, 2, False)):
            with self.subTest(left=left, right=right):
                result = evaluate_expression(LessThan(Number(left), Number(right)), self.env)
                self.assertIs(result, expected)

    def test_natural_number_equality(self) -> None:
        self.assertIs(evaluate_expression(Equal(Number(2), Number(2)), self.env), True)
        self.assertIs(evaluate_expression(Equal(Number(2), Number(3)), self.env), False)

    def test_boolean_equality(self) -> None:
        for left in (True, False):
            for right in (True, False):
                with self.subTest(left=left, right=right):
                    result = evaluate_expression(Equal(Boolean(left), Boolean(right)), self.env)
                    self.assertIs(result, left == right)

    def test_and_truth_table(self) -> None:
        for left in (True, False):
            for right in (True, False):
                with self.subTest(left=left, right=right):
                    result = evaluate_expression(And(Boolean(left), Boolean(right)), self.env)
                    self.assertIs(result, left and right)

    def test_or_truth_table(self) -> None:
        for left in (True, False):
            for right in (True, False):
                with self.subTest(left=left, right=right):
                    result = evaluate_expression(Or(Boolean(left), Boolean(right)), self.env)
                    self.assertIs(result, left or right)

    def test_not(self) -> None:
        self.assertIs(evaluate_expression(Not(Boolean(True)), self.env), False)
        self.assertIs(evaluate_expression(Not(Boolean(False)), self.env), True)

    def test_nested_arithmetic_expressions(self) -> None:
        self.env.declare("x", 4)
        expression = Multiply(
            Add(Variable("x"), Number(2)),
            Subtract(Number(3), Number(5)),
        )
        self.assertEqual(evaluate_expression(expression, self.env), 0)

    def test_nested_boolean_and_arithmetic_expressions(self) -> None:
        self.env.declare("x", 4)
        expression = And(
            GreaterThan(Add(Variable("x"), Number(2)), Number(5)),
            Or(
                Not(Equal(Multiply(Number(2), Number(3)), Number(6))),
                LessThan(Subtract(Number(1), Number(2)), Number(1)),
            ),
        )
        self.assertIs(evaluate_expression(expression, self.env), True)

    def test_and_short_circuits_false_left_operand(self) -> None:
        expression = And(Boolean(False), Variable("missing"))
        self.assertIs(evaluate_expression(expression, self.env), False)

    def test_or_short_circuits_true_left_operand(self) -> None:
        expression = Or(Boolean(True), Variable("missing"))
        self.assertIs(evaluate_expression(expression, self.env), True)

    def test_and_evaluates_right_operand_when_left_is_true(self) -> None:
        with self.assertRaises(NameError):
            evaluate_expression(And(Boolean(True), Variable("missing")), self.env)

    def test_or_evaluates_right_operand_when_left_is_false(self) -> None:
        with self.assertRaises(NameError):
            evaluate_expression(Or(Boolean(False), Variable("missing")), self.env)

    def test_short_circuit_skips_invalid_right_operands(self) -> None:
        expressions = (
            (And(Boolean(False), Number(1)), False),
            (Or(Boolean(True), Number(0)), True),
        )
        for expression, expected in expressions:
            with self.subTest(expression=expression):
                self.assertIs(evaluate_expression(expression, self.env), expected)

    def test_arithmetic_and_ordering_reject_boolean_operands_on_either_side(self) -> None:
        for node in (Add, Subtract, Multiply, GreaterThan, LessThan):
            for value in (True, False):
                for left, right in ((Boolean(value), Number(1)), (Number(1), Boolean(value))):
                    with self.subTest(node=node.__name__, left=left, right=right):
                        with self.assertRaisesRegex(TypeError, "requires a natural number"):
                            evaluate_expression(node(left, right), self.env)

    def test_boolean_operators_reject_integer_left_operands(self) -> None:
        for node in (And, Or):
            for value in (0, 1):
                with self.subTest(node=node.__name__, value=value):
                    with self.assertRaisesRegex(TypeError, "requires a Boolean"):
                        evaluate_expression(node(Number(value), Boolean(True)), self.env)

    def test_boolean_operators_reject_evaluated_integer_right_operands(self) -> None:
        for node, left in ((And, True), (Or, False)):
            for value in (0, 1):
                with self.subTest(node=node.__name__, value=value):
                    with self.assertRaisesRegex(TypeError, "requires a Boolean"):
                        evaluate_expression(node(Boolean(left), Number(value)), self.env)

    def test_not_rejects_integers(self) -> None:
        for value in (0, 1):
            with self.subTest(value=value):
                with self.assertRaisesRegex(TypeError, "requires a Boolean"):
                    evaluate_expression(Not(Number(value)), self.env)

    def test_equality_rejects_mixed_types(self) -> None:
        for number, boolean in ((0, False), (1, True), (2, False)):
            for left, right in ((Number(number), Boolean(boolean)), (Boolean(boolean), Number(number))):
                with self.subTest(left=left, right=right):
                    with self.assertRaisesRegex(TypeError, "same type"):
                        evaluate_expression(Equal(left, right), self.env)

    def test_number_literals_reject_non_integers(self) -> None:
        for value in (True, False, 1.5, "3", None):
            with self.subTest(value=value):
                with self.assertRaisesRegex(TypeError, "Number requires a natural number"):
                    evaluate_expression(Number(value), self.env)

    def test_negative_number_literals_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "non-negative"):
            evaluate_expression(Number(-1), self.env)

    def test_boolean_literals_reject_non_booleans(self) -> None:
        for value in (0, 1, "true", None):
            with self.subTest(value=value):
                with self.assertRaisesRegex(TypeError, "Boolean requires a Boolean"):
                    evaluate_expression(Boolean(value), self.env)

    def test_invalid_environment_values_are_rejected(self) -> None:
        for value in (1.5, "3", None, -1):
            with self.subTest(value=value):
                env = Environment()
                env.declare("invalid", value)
                error = ValueError if type(value) is int else TypeError
                with self.assertRaisesRegex(error, "Variable 'invalid'"):
                    evaluate_expression(Variable("invalid"), env)

    def test_unsupported_expressions_are_rejected(self) -> None:
        class UnknownExpression(Expression):
            pass

        for expression in (Expression(), UnknownExpression(), Skip(), None):
            with self.subTest(expression=expression):
                with self.assertRaisesRegex(TypeError, "Unsupported expression"):
                    evaluate_expression(expression, self.env)


if __name__ == "__main__":
    unittest.main()
