"""Tests for ScopeIMP expressions, commands, and runtime validation."""

import unittest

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
from scopeimp.environment import Environment
from scopeimp.interpreter import evaluate_expression, execute_command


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


class CommandExecutionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Environment()

    def test_skip_does_nothing(self) -> None:
        self.env.declare("x", 1)
        self.assertIsNone(execute_command(Skip(), self.env))
        self.assertEqual(self.env.lookup("x"), 1)

    def test_let_evaluates_initializer_and_preserves_runtime_type(self) -> None:
        self.env.declare("x", 3)
        self.assertIsNone(
            execute_command(Let("y", "nat", Add(Variable("x"), Number(2))), self.env)
        )
        self.assertEqual(self.env.lookup("y"), 5)
        self.assertIs(type(self.env.lookup("y")), int)
        execute_command(Let("flag", "bool", Not(Boolean(True))), self.env)
        self.assertIs(self.env.lookup("flag"), False)

    def test_let_rejects_existing_binding_in_current_or_enclosing_scope(self) -> None:
        self.env.declare("x", 1)
        for command in (Let("x", "nat", Number(2)), Block(Let("x", "nat", Number(2)))):
            with self.subTest(command=command):
                with self.assertRaisesRegex(ValueError, "already declared"):
                    execute_command(command, self.env)
                self.assertEqual(self.env.lookup("x"), 1)

    def test_failed_initializer_does_not_create_a_binding(self) -> None:
        with self.assertRaises(NameError):
            execute_command(Let("x", "nat", Variable("missing")), self.env)
        with self.assertRaises(NameError):
            self.env.lookup("x")

    def test_shadow_initializer_uses_enclosing_binding_and_assign_updates_shadow(self) -> None:
        self.env.declare("x", 10)
        self.env.declare("seen", 0)
        command = Block(Sequence(
            Shadow("x", "nat", Add(Variable("x"), Number(1))),
            Sequence(
                Assign("x", Add(Variable("x"), Number(1))),
                Assign("seen", Variable("x")),
            ),
        ))
        self.assertIsNone(execute_command(command, self.env))
        self.assertEqual(self.env.lookup("seen"), 12)
        self.assertEqual(self.env.lookup("x"), 10)

    def test_shadow_rejects_missing_enclosing_binding(self) -> None:
        with self.assertRaisesRegex(NameError, "no enclosing binding"):
            execute_command(Block(Shadow("missing", "nat", Number(1))), self.env)
        with self.assertRaises(NameError):
            self.env.lookup("missing")

    def test_shadow_rejects_a_second_binding_in_current_scope(self) -> None:
        self.env.declare("x", 1)
        command = Block(Sequence(
            Shadow("x", "nat", Number(2)),
            Shadow("x", "nat", Number(3)),
        ))
        with self.assertRaisesRegex(ValueError, "current scope"):
            execute_command(command, self.env)
        self.assertEqual(self.env.lookup("x"), 1)

    def test_assign_evaluates_expression_and_updates_enclosing_binding(self) -> None:
        self.env.declare("x", 3)
        command = Block(Block(Assign("x", Multiply(Variable("x"), Number(2)))))
        self.assertIsNone(execute_command(command, self.env))
        self.assertEqual(self.env.lookup("x"), 6)
        execute_command(Assign("x", Boolean(False)), self.env)
        self.assertIs(self.env.lookup("x"), False)

    def test_assign_rejects_undefined_variable(self) -> None:
        with self.assertRaisesRegex(NameError, "Undefined variable.*missing"):
            execute_command(Assign("missing", Number(1)), self.env)
        with self.assertRaises(NameError):
            self.env.lookup("missing")

    def test_sequence_executes_commands_in_order(self) -> None:
        command = Sequence(
            Let("x", "nat", Number(1)),
            Assign("x", Add(Variable("x"), Number(2))),
        )
        self.assertIsNone(execute_command(command, self.env))
        self.assertEqual(self.env.lookup("x"), 3)

    def test_sequence_stops_on_runtime_error(self) -> None:
        command = Sequence(
            Assign("missing", Number(1)),
            Let("unreachable", "nat", Number(2)),
        )
        with self.assertRaises(NameError):
            execute_command(command, self.env)
        with self.assertRaises(NameError):
            self.env.lookup("unreachable")

    def test_block_removes_local_bindings(self) -> None:
        command = Block(Let("local", "nat", Number(1)))
        self.assertIsNone(execute_command(command, self.env))
        with self.assertRaises(NameError):
            self.env.lookup("local")
        # Reusing the name confirms the old local binding was discarded.
        execute_command(command, self.env)
        with self.assertRaisesRegex(RuntimeError, "global scope"):
            self.env.pop_scope()

    def test_nested_blocks_restore_each_enclosing_binding(self) -> None:
        self.env.declare("x", 1)
        self.env.declare("inner", 0)
        self.env.declare("outer", 0)
        command = Block(Sequence(
            Shadow("x", "nat", Number(2)),
            Sequence(
                Block(Sequence(
                    Shadow("x", "nat", Number(3)),
                    Assign("inner", Variable("x")),
                )),
                Assign("outer", Variable("x")),
            ),
        ))
        execute_command(command, self.env)
        self.assertEqual(self.env.lookup("inner"), 3)
        self.assertEqual(self.env.lookup("outer"), 2)
        self.assertEqual(self.env.lookup("x"), 1)

    def test_nested_blocks_clean_up_after_exception_and_preserve_caller_scope(self) -> None:
        self.env.push_scope()
        self.env.declare("caller", 7)
        command = Block(Sequence(
            Let("local", "nat", Number(1)),
            Block(Sequence(
                Let("deeper", "bool", Boolean(True)),
                Assign("missing", Number(0)),
            )),
        ))
        with self.assertRaises(NameError):
            execute_command(command, self.env)
        for name in ("local", "deeper"):
            with self.subTest(name=name):
                with self.assertRaises(NameError):
                    self.env.lookup(name)
        self.assertEqual(self.env.lookup("caller"), 7)
        self.env.pop_scope()
        with self.assertRaises(RuntimeError):
            self.env.pop_scope()

    def test_if_executes_only_selected_branch(self) -> None:
        self.env.declare("x", 0)
        for condition in (True, False):
            with self.subTest(condition=condition):
                selected = Assign("x", Number(2 if condition else 3))
                unselected = Assign("missing", Number(1))
                command = If(
                    Boolean(condition),
                    selected if condition else unselected,
                    unselected if condition else selected,
                )
                self.assertIsNone(execute_command(command, self.env))
                self.assertEqual(self.env.lookup("x"), 2 if condition else 3)

    def test_if_and_while_require_boolean_conditions(self) -> None:
        self.env.declare("x", 0)
        for value in (0, 1):
            for command in (
                If(Number(value), Assign("x", Number(1)), Assign("x", Number(2))),
                While(Number(value), Assign("x", Number(3))),
            ):
                with self.subTest(command=command):
                    with self.assertRaisesRegex(TypeError, "requires a Boolean"):
                        execute_command(command, self.env)
                    self.assertEqual(self.env.lookup("x"), 0)

    def test_while_rechecks_condition_and_executes_body_blocks(self) -> None:
        self.env.declare("remaining", 3)
        self.env.declare("runs", 0)
        command = While(
            GreaterThan(Variable("remaining"), Number(0)),
            Block(Sequence(
                Let("local", "nat", Number(1)),
                Sequence(
                    Assign("runs", Add(Variable("runs"), Variable("local"))),
                    Assign("remaining", Subtract(Variable("remaining"), Number(1))),
                ),
            )),
        )
        self.assertIsNone(execute_command(command, self.env))
        self.assertEqual(self.env.lookup("remaining"), 0)
        self.assertEqual(self.env.lookup("runs"), 3)
        with self.assertRaises(NameError):
            self.env.lookup("local")

    def test_while_false_skips_body(self) -> None:
        self.assertIsNone(execute_command(
            While(Boolean(False), Assign("missing", Number(1))), self.env
        ))

    def test_while_validates_condition_on_every_iteration(self) -> None:
        self.env.declare("flag", True)
        command = While(Variable("flag"), Assign("flag", Number(0)))
        with self.assertRaisesRegex(TypeError, "While requires a Boolean"):
            execute_command(command, self.env)
        self.assertIs(type(self.env.lookup("flag")), int)

    def test_while_many_iterations_do_not_grow_call_stack(self) -> None:
        self.env.declare("x", 0)
        command = While(
            LessThan(Variable("x"), Number(2000)),
            Assign("x", Add(Variable("x"), Number(1))),
        )
        execute_command(command, self.env)
        self.assertEqual(self.env.lookup("x"), 2000)

    def test_repeat_evaluates_count_once_before_body(self) -> None:
        self.env.declare("count", 2)
        self.env.declare("runs", 0)
        command = Repeat(
            Add(Variable("count"), Number(1)),
            Sequence(
                Assign("count", Number(0)),
                Assign("runs", Add(Variable("runs"), Number(1))),
            ),
        )
        self.assertIsNone(execute_command(command, self.env))
        self.assertEqual(self.env.lookup("runs"), 3)
        self.assertEqual(self.env.lookup("count"), 0)

    def test_repeat_zero_skips_body(self) -> None:
        self.assertIsNone(execute_command(
            Repeat(Number(0), Assign("missing", Number(1))), self.env
        ))

    def test_repeat_creates_fresh_scope_for_each_iteration(self) -> None:
        self.env.declare("total", 0)
        command = Repeat(Number(3), Sequence(
            Let("local", "nat", Number(7)),
            Assign("total", Add(Variable("total"), Variable("local"))),
        ))
        execute_command(command, self.env)
        self.assertEqual(self.env.lookup("total"), 21)
        with self.assertRaises(NameError):
            self.env.lookup("local")
        with self.assertRaises(RuntimeError):
            self.env.pop_scope()

    def test_repeat_shadowing_is_fresh_each_iteration(self) -> None:
        self.env.declare("x", 1)
        self.env.declare("total", 0)
        command = Repeat(Number(3), Sequence(
            Shadow("x", "nat", Add(Variable("x"), Number(1))),
            Assign("total", Add(Variable("total"), Variable("x"))),
        ))
        execute_command(command, self.env)
        self.assertEqual(self.env.lookup("total"), 6)
        self.assertEqual(self.env.lookup("x"), 1)

    def test_repeat_many_iterations_do_not_grow_call_stack(self) -> None:
        self.env.declare("x", 0)
        command = Repeat(Number(2000), Assign("x", Add(Variable("x"), Number(1))))
        execute_command(command, self.env)
        self.assertEqual(self.env.lookup("x"), 2000)

    def test_repeat_rejects_invalid_counts_without_executing_body(self) -> None:
        self.env.declare("runs", 0)
        for count, error in (
            (Boolean(True), TypeError),
            (Boolean(False), TypeError),
            (Number(-1), ValueError),
            (Number(1.5), TypeError),
            (Number("3"), TypeError),
        ):
            with self.subTest(count=count):
                command = Repeat(count, Assign("runs", Number(1)))
                with self.assertRaises(error):
                    execute_command(command, self.env)
                self.assertEqual(self.env.lookup("runs"), 0)
                with self.assertRaises(RuntimeError):
                    self.env.pop_scope()

    def test_repeat_cleans_up_scope_after_body_error(self) -> None:
        self.env.declare("x", 1)
        self.env.declare("runs", 0)
        command = Repeat(Number(3), Sequence(
            Shadow("x", "nat", Number(2)),
            Sequence(
                Assign("runs", Add(Variable("runs"), Number(1))),
                Assign("missing", Number(1)),
            ),
        ))
        with self.assertRaises(NameError):
            execute_command(command, self.env)
        self.assertEqual(self.env.lookup("x"), 1)
        self.assertEqual(self.env.lookup("runs"), 1)
        with self.assertRaises(RuntimeError):
            self.env.pop_scope()

    def test_return_evaluates_expression_and_preserves_type(self) -> None:
        self.env.declare("x", 2)
        self.assertEqual(
            execute_command(Return(Add(Variable("x"), Number(3))), self.env), 5
        )
        for expression, expected in ((Number(0), 0), (Boolean(False), False), (Boolean(True), True)):
            with self.subTest(expression=expression):
                result = execute_command(Return(expression), self.env)
                self.assertEqual(result, expected)
                self.assertIs(type(result), type(expected))

    def test_return_propagates_through_sequence_including_zero_and_false(self) -> None:
        for expression, expected in ((Number(0), 0), (Boolean(False), False)):
            with self.subTest(expression=expression):
                command = Sequence(
                    Sequence(Skip(), Return(expression)),
                    Assign("missing", Number(1)),
                )
                result = execute_command(command, self.env)
                self.assertEqual(result, expected)
                self.assertIs(type(result), type(expected))

    def test_return_from_nested_blocks_cleans_up_and_preserves_caller_scope(self) -> None:
        self.env.declare("x", 1)
        self.env.push_scope()
        self.env.declare("caller", 7)
        command = Sequence(
            Block(Sequence(
                Shadow("x", "nat", Number(2)),
                Block(Sequence(
                    Let("local", "nat", Number(3)),
                    Return(Add(Variable("x"), Variable("local"))),
                )),
            )),
            Assign("missing", Number(1)),
        )
        self.assertEqual(execute_command(command, self.env), 5)
        self.assertEqual(self.env.lookup("x"), 1)
        self.assertEqual(self.env.lookup("caller"), 7)
        with self.assertRaises(NameError):
            self.env.lookup("local")
        self.env.pop_scope()
        with self.assertRaises(RuntimeError):
            self.env.pop_scope()

    def test_return_propagates_from_either_if_branch(self) -> None:
        for condition in (True, False):
            with self.subTest(condition=condition):
                selected = Return(Boolean(False))
                unselected = Assign("missing", Number(1))
                command = Sequence(
                    If(
                        Boolean(condition),
                        selected if condition else unselected,
                        unselected if condition else selected,
                    ),
                    Assign("unreachable", Number(1)),
                )
                self.assertIs(execute_command(command, self.env), False)

    def test_return_exits_while_before_rechecking_condition(self) -> None:
        for expression, expected in ((Number(0), 0), (Boolean(False), False)):
            with self.subTest(expression=expression):
                self.env = Environment()
                self.env.declare("flag", True)
                command = Sequence(
                    While(Variable("flag"), Block(Sequence(
                        Assign("flag", Number(0)),
                        Return(expression),
                    ))),
                    Assign("unreachable", Number(1)),
                )
                result = execute_command(command, self.env)
                self.assertEqual(result, expected)
                self.assertIs(type(result), type(expected))
                with self.assertRaises(RuntimeError):
                    self.env.pop_scope()

    def test_return_exits_repeat_and_cleans_up_all_iteration_scopes(self) -> None:
        self.env.declare("x", 1)
        self.env.declare("runs", 0)
        command = Sequence(
            Repeat(Number(5), Sequence(
                Shadow("x", "nat", Number(2)),
                Block(Sequence(
                    Assign("runs", Add(Variable("runs"), Number(1))),
                    Return(Boolean(False)),
                )),
            )),
            Assign("unreachable", Number(1)),
        )
        self.assertIs(execute_command(command, self.env), False)
        self.assertEqual(self.env.lookup("runs"), 1)
        self.assertEqual(self.env.lookup("x"), 1)
        with self.assertRaises(RuntimeError):
            self.env.pop_scope()

    def test_return_propagates_through_nested_loops(self) -> None:
        command = While(Boolean(True), Repeat(Number(3), Block(Return(Number(0)))))
        result = execute_command(command, self.env)
        self.assertEqual(result, 0)
        self.assertIs(type(result), int)
        with self.assertRaises(RuntimeError):
            self.env.pop_scope()

    def test_return_expression_error_also_cleans_up_scopes(self) -> None:
        command = Repeat(Number(3), Block(Sequence(
            Let("local", "nat", Number(1)),
            Return(Variable("missing")),
        )))
        with self.assertRaises(NameError):
            execute_command(command, self.env)
        with self.assertRaises(NameError):
            self.env.lookup("local")
        with self.assertRaises(RuntimeError):
            self.env.pop_scope()

    def test_unsupported_commands_are_rejected(self) -> None:
        class UnknownCommand(Command):
            pass

        for command in (Command(), UnknownCommand(), Number(1), None):
            with self.subTest(command=command):
                with self.assertRaisesRegex(TypeError, "Unsupported command"):
                    execute_command(command, self.env)


if __name__ == "__main__":
    unittest.main()
