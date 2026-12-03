"""Static typing tests for expressions, declarations, scopes, and commands."""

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
from scopeimp.interpreter import execute_command
from scopeimp.type_checker import TypeEnvironment, check_command, check_expression


class TypeEnvironmentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = TypeEnvironment()

    def test_global_scope_starts_empty_and_cannot_be_popped(self) -> None:
        with self.assertRaisesRegex(NameError, "Undeclared variable.*missing"):
            self.env.lookup("missing")
        with self.assertRaisesRegex(RuntimeError, "global type scope"):
            self.env.pop_scope()
        self.env.declare("x", "Nat")
        self.assertEqual(self.env.lookup("x"), "Nat")

    def test_nested_lookup_and_shadowing_restore_outer_type(self) -> None:
        self.env.declare("x", "Nat")
        self.env.push_scope()
        self.env.shadow("x", "Bool")
        self.env.push_scope()
        self.assertEqual(self.env.lookup("x"), "Bool")
        self.env.shadow("x", "Nat")
        self.assertEqual(self.env.lookup("x"), "Nat")
        self.env.pop_scope()
        self.assertEqual(self.env.lookup("x"), "Bool")
        self.env.pop_scope()
        self.assertEqual(self.env.lookup("x"), "Nat")

    def test_popped_declarations_are_not_visible(self) -> None:
        self.env.push_scope()
        self.env.declare("local", "Bool")
        self.env.pop_scope()
        with self.assertRaises(NameError):
            self.env.lookup("local")
        self.env.declare("local", "Nat")
        self.assertEqual(self.env.lookup("local"), "Nat")

    def test_let_rejects_names_in_current_and_distant_enclosing_scopes(self) -> None:
        self.env.declare("x", "Nat")
        with self.assertRaises(ValueError):
            self.env.declare("x", "Nat")
        self.env.push_scope()
        self.env.push_scope()
        with self.assertRaises(ValueError):
            self.env.declare("x", "Bool")
        self.assertEqual(self.env.lookup("x"), "Nat")

    def test_shadow_requires_an_enclosing_binding(self) -> None:
        with self.assertRaisesRegex(NameError, "no enclosing binding"):
            self.env.shadow("missing", "Nat")
        self.env.push_scope()
        with self.assertRaises(NameError):
            self.env.shadow("missing", "Nat")

    def test_shadow_rejects_a_current_scope_binding(self) -> None:
        self.env.declare("x", "Nat")
        self.env.push_scope()
        self.env.shadow("x", "Bool")
        with self.assertRaisesRegex(ValueError, "current scope"):
            self.env.shadow("x", "Nat")
        self.env.declare("local", "Nat")
        with self.assertRaises(ValueError):
            self.env.shadow("local", "Bool")
        self.assertEqual(self.env.lookup("x"), "Bool")

    def test_copy_does_not_share_scope_dictionaries(self) -> None:
        self.env.declare("x", "Nat")
        self.env.push_scope()
        copied = self.env.copy()
        copied.shadow("x", "Bool")
        copied.pop_scope()
        copied.declare("other", "Nat")
        self.assertEqual(self.env.lookup("x"), "Nat")
        with self.assertRaises(NameError):
            self.env.lookup("other")

    def test_type_environments_and_runtime_values_are_independent(self) -> None:
        self.env.declare("x", "Nat")
        runtime = Environment()
        runtime.declare("x", False)
        self.assertEqual(self.env.lookup("x"), "Nat")
        self.assertIs(runtime.lookup("x"), False)
        with self.assertRaises(NameError):
            TypeEnvironment().lookup("x")

    def test_type_names_are_normalized_and_unknown_types_rejected(self) -> None:
        for spelling, expected in (
            ("Nat", "Nat"), ("nat", "Nat"), ("int", "Nat"),
            ("Bool", "Bool"), ("bool", "Bool"),
        ):
            with self.subTest(spelling=spelling):
                self.env.declare(spelling, spelling)
                self.assertEqual(self.env.lookup(spelling), expected)
        for method in (self.env.declare, self.env.shadow):
            with self.subTest(method=method.__name__):
                with self.assertRaisesRegex(TypeError, "Unknown declared type"):
                    method("invalid", "String")


class ExpressionTypeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = TypeEnvironment()

    def test_natural_literals(self) -> None:
        for value in (0, 1, 10**100):
            with self.subTest(value=value):
                self.assertEqual(check_expression(Number(value), self.env), "Nat")

    def test_boolean_literals(self) -> None:
        for value in (True, False):
            with self.subTest(value=value):
                self.assertEqual(check_expression(Boolean(value), self.env), "Bool")

    def test_malformed_literals_do_not_confuse_booleans_and_naturals(self) -> None:
        for expression in (
            Number(True), Number(False), Number(-1), Number(1.5), Number("1"),
            Boolean(0), Boolean(1), Boolean("true"), Boolean(None),
        ):
            with self.subTest(expression=expression):
                with self.assertRaisesRegex(TypeError, "literal"):
                    check_expression(expression, self.env)

    def test_variable_type_lookup(self) -> None:
        self.env.declare("x", "Nat")
        self.env.declare("flag", "Bool")
        self.assertEqual(check_expression(Variable("x"), self.env), "Nat")
        self.assertEqual(check_expression(Variable("flag"), self.env), "Bool")
        with self.assertRaisesRegex(NameError, "missing"):
            check_expression(Variable("missing"), self.env)

    def test_arithmetic_produces_nat(self) -> None:
        for node in (Add, Subtract, Multiply):
            with self.subTest(node=node.__name__):
                self.assertEqual(check_expression(node(Number(2), Number(5)), self.env), "Nat")

    def test_arithmetic_and_ordering_require_nat_on_both_sides(self) -> None:
        for node in (Add, Subtract, Multiply, GreaterThan, LessThan):
            for left, right in (
                (Boolean(True), Number(1)),
                (Number(1), Boolean(False)),
                (Boolean(True), Boolean(False)),
            ):
                with self.subTest(node=node.__name__, left=left, right=right):
                    with self.assertRaisesRegex(TypeError, "requires Nat"):
                        check_expression(node(left, right), self.env)

    def test_ordering_comparisons_produce_bool(self) -> None:
        for node in (GreaterThan, LessThan):
            with self.subTest(node=node.__name__):
                self.assertEqual(check_expression(node(Number(2), Number(5)), self.env), "Bool")

    def test_equality_accepts_matching_nat_or_bool_operands(self) -> None:
        for expression in (
            Equal(Number(1), Number(2)),
            Equal(Boolean(True), Boolean(False)),
        ):
            with self.subTest(expression=expression):
                self.assertEqual(check_expression(expression, self.env), "Bool")

    def test_equality_rejects_mixed_types(self) -> None:
        for left, right in (
            (Number(0), Boolean(False)),
            (Boolean(True), Number(1)),
        ):
            with self.subTest(left=left, right=right):
                with self.assertRaisesRegex(TypeError, "matching operand types"):
                    check_expression(Equal(left, right), self.env)

    def test_boolean_operators(self) -> None:
        for expression in (
            And(Boolean(True), Boolean(False)),
            Or(Boolean(True), Boolean(False)),
            Not(Boolean(True)),
        ):
            with self.subTest(expression=expression):
                self.assertEqual(check_expression(expression, self.env), "Bool")

    def test_boolean_operators_reject_nat_operands(self) -> None:
        for expression in (
            And(Number(0), Boolean(True)), And(Boolean(False), Number(1)),
            Or(Number(1), Boolean(False)), Or(Boolean(True), Number(0)),
            Not(Number(0)), Not(Number(1)),
        ):
            with self.subTest(expression=expression):
                with self.assertRaisesRegex(TypeError, "requires Bool"):
                    check_expression(expression, self.env)

    def test_static_check_does_not_short_circuit(self) -> None:
        for expression in (
            And(Boolean(False), Variable("missing")),
            Or(Boolean(True), Variable("missing")),
        ):
            with self.subTest(expression=expression):
                with self.assertRaises(NameError):
                    check_expression(expression, self.env)

    def test_nested_expressions(self) -> None:
        self.env.declare("x", "Nat")
        expression = And(
            GreaterThan(Add(Variable("x"), Number(2)), Multiply(Number(2), Number(3))),
            Not(Equal(Subtract(Number(1), Number(3)), Number(0))),
        )
        self.assertEqual(check_expression(expression, self.env), "Bool")

    def test_unsupported_expressions(self) -> None:
        class UnknownExpression(Expression):
            pass

        for expression in (Expression(), UnknownExpression(), Skip(), None):
            with self.subTest(expression=expression):
                with self.assertRaisesRegex(TypeError, "Unsupported expression"):
                    check_expression(expression, self.env)


class CommandTypeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = TypeEnvironment()

    def test_skip_and_fresh_environment(self) -> None:
        self.assertIsNone(check_command(Skip(), self.env))
        self.assertIsNone(check_command(Let("x", "Nat", Number(1))))
        with self.assertRaises(NameError):
            check_command(Assign("x", Number(2)))

    def test_let_initializers_match_declared_types(self) -> None:
        check_command(Let("x", "Nat", Add(Number(1), Number(2))), self.env)
        check_command(Let("flag", "Bool", LessThan(Variable("x"), Number(4))), self.env)
        self.assertEqual(self.env.lookup("x"), "Nat")
        self.assertEqual(self.env.lookup("flag"), "Bool")

    def test_initialization_type_mismatch_does_not_add_binding(self) -> None:
        for declared_type, initializer in (("Nat", Boolean(True)), ("Bool", Number(1))):
            with self.subTest(declared_type=declared_type):
                with self.assertRaisesRegex(TypeError, "Initializer.*requires"):
                    check_command(Let("x", declared_type, initializer), self.env)
                with self.assertRaises(NameError):
                    self.env.lookup("x")

    def test_unknown_declared_type_is_rejected(self) -> None:
        for node in (Let, Shadow):
            with self.subTest(node=node.__name__):
                with self.assertRaisesRegex(TypeError, "Unknown declared type"):
                    check_command(node("x", "Float", Number(1)), self.env)

    def test_undeclared_initializers_and_self_reference_are_rejected(self) -> None:
        for name in ("missing", "x"):
            with self.subTest(name=name):
                with self.assertRaises(NameError):
                    check_command(Let("x", "Nat", Variable(name)), self.env)
                with self.assertRaises(NameError):
                    self.env.lookup("x")

    def test_let_cannot_redeclare_in_current_or_enclosing_scope(self) -> None:
        check_command(Let("x", "Nat", Number(1)), self.env)
        for command in (
            Let("x", "Nat", Number(2)),
            Block(Block(Let("x", "Nat", Number(2)))),
        ):
            with self.subTest(command=command):
                with self.assertRaisesRegex(ValueError, "active scope"):
                    check_command(command, self.env)

    def test_assignments_match_existing_types_and_do_not_change_them(self) -> None:
        self.env.declare("x", "Nat")
        self.env.declare("flag", "Bool")
        check_command(Block(Assign("x", Number(2))), self.env)
        check_command(Assign("flag", Boolean(False)), self.env)
        for command in (Assign("x", Boolean(True)), Assign("flag", Number(0))):
            with self.subTest(command=command):
                with self.assertRaisesRegex(TypeError, "Assignment.*requires"):
                    check_command(command, self.env)
        self.assertEqual(self.env.lookup("x"), "Nat")
        self.assertEqual(self.env.lookup("flag"), "Bool")

    def test_assignment_to_undeclared_variable_is_rejected(self) -> None:
        with self.assertRaisesRegex(NameError, "missing"):
            check_command(Assign("missing", Number(1)), self.env)

    def test_sequence_makes_prior_declaration_available(self) -> None:
        check_command(Sequence(
            Let("x", "Nat", Number(1)),
            Assign("x", Add(Variable("x"), Number(2))),
        ), self.env)
        self.assertEqual(self.env.lookup("x"), "Nat")

    def test_shadow_can_change_type_and_initializer_sees_outer_binding(self) -> None:
        self.env.declare("x", "Nat")
        command = Block(Sequence(
            Shadow("x", "Bool", Equal(Variable("x"), Number(1))),
            Assign("x", Boolean(False)),
        ))
        check_command(command, self.env)
        self.assertEqual(self.env.lookup("x"), "Nat")
        check_command(Assign("x", Number(2)), self.env)

    def test_assignment_uses_nearest_shadowed_type(self) -> None:
        self.env.declare("x", "Nat")
        command = Block(Sequence(
            Shadow("x", "Bool", Boolean(True)),
            Block(Assign("x", Number(2))),
        ))
        with self.assertRaisesRegex(TypeError, "Assignment.*requires Bool, got Nat"):
            check_command(command, self.env)
        self.assertEqual(self.env.lookup("x"), "Nat")

    def test_shadow_initializer_must_match_its_new_declared_type(self) -> None:
        self.env.declare("x", "Nat")
        with self.assertRaisesRegex(TypeError, "Initializer.*requires Bool"):
            check_command(Block(Shadow("x", "Bool", Variable("x"))), self.env)
        self.assertEqual(self.env.lookup("x"), "Nat")

    def test_shadow_requires_enclosing_name_and_no_current_binding(self) -> None:
        with self.assertRaisesRegex(NameError, "no enclosing binding"):
            check_command(Block(Shadow("missing", "Nat", Number(1))), self.env)
        self.env.declare("x", "Nat")
        for command in (
            Shadow("x", "Nat", Number(1)),
            Block(Sequence(
                Shadow("x", "Nat", Number(2)),
                Shadow("x", "Bool", Boolean(True)),
            )),
        ):
            with self.subTest(command=command):
                with self.assertRaisesRegex(ValueError, "current scope"):
                    check_command(command, self.env)

    def test_nested_blocks_discard_local_types_and_restore_shadowed_types(self) -> None:
        self.env.declare("x", "Nat")
        command = Block(Sequence(
            Shadow("x", "Bool", Boolean(True)),
            Sequence(
                Block(Sequence(
                    Shadow("x", "Nat", Number(2)),
                    Let("local", "Nat", Variable("x")),
                )),
                Assign("x", Boolean(False)),
            ),
        ))
        check_command(command, self.env)
        self.assertEqual(self.env.lookup("x"), "Nat")
        with self.assertRaises(NameError):
            self.env.lookup("local")

    def test_nested_scopes_are_removed_on_error_without_removing_caller_scope(self) -> None:
        self.env.push_scope()
        self.env.declare("caller", "Nat")
        command = Block(Sequence(
            Let("local", "Nat", Number(1)),
            Repeat(Number(2), Block(Assign("missing", Number(1)))),
        ))
        with self.assertRaises(NameError):
            check_command(command, self.env)
        with self.assertRaises(NameError):
            self.env.lookup("local")
        self.assertEqual(self.env.lookup("caller"), "Nat")
        self.env.pop_scope()
        with self.assertRaises(RuntimeError):
            self.env.pop_scope()

    def test_popped_names_cannot_be_used_but_can_be_redeclared(self) -> None:
        check_command(Block(Let("local", "Nat", Number(1))), self.env)
        with self.assertRaises(NameError):
            check_command(Return(Variable("local")), self.env)
        check_command(Let("local", "Bool", Boolean(True)), self.env)
        self.assertEqual(self.env.lookup("local"), "Bool")

    def test_if_and_while_require_bool_conditions(self) -> None:
        for command in (
            If(Number(0), Skip(), Skip()),
            If(Number(1), Skip(), Skip()),
            While(Number(0), Skip()),
            While(Number(1), Skip()),
        ):
            with self.subTest(command=command):
                with self.assertRaisesRegex(TypeError, "condition requires Bool"):
                    check_command(command, self.env)

    def test_both_if_branches_are_checked_without_executing_them(self) -> None:
        for condition in (True, False):
            with self.subTest(condition=condition):
                command = If(
                    Boolean(condition),
                    Skip() if condition else Return(Boolean(False)),
                    Return(Boolean(False)) if condition else Skip(),
                )
                with self.assertRaisesRegex(TypeError, "Return requires Nat"):
                    check_command(command, self.env)

    def test_branch_local_declarations_are_independent(self) -> None:
        command = If(
            Boolean(True),
            Block(Let("local", "Nat", Number(1))),
            Block(Let("local", "Bool", Boolean(True))),
        )
        check_command(command, self.env)
        with self.assertRaises(NameError):
            self.env.lookup("local")

    def test_matching_declarations_in_both_branches_are_available_after_if(self) -> None:
        command = Sequence(
            If(Boolean(False), Let("x", "Nat", Number(1)), Let("x", "Nat", Number(2))),
            Return(Variable("x")),
        )
        check_command(command, self.env)
        self.assertEqual(self.env.lookup("x"), "Nat")

    def test_if_branches_cannot_use_each_others_declarations(self) -> None:
        command = If(Boolean(True), Let("x", "Nat", Number(1)), Return(Variable("x")))
        with self.assertRaisesRegex(NameError, "Undeclared variable.*x"):
            check_command(command, self.env)
        with self.assertRaises(NameError):
            self.env.lookup("x")

    def test_inconsistent_unscoped_branch_declarations_are_rejected(self) -> None:
        for true_branch, false_branch in (
            (Let("x", "Nat", Number(1)), Skip()),
            (Skip(), Let("x", "Nat", Number(1))),
            (Let("x", "Nat", Number(1)), Let("x", "Bool", Boolean(True))),
        ):
            with self.subTest(true_branch=true_branch, false_branch=false_branch):
                with self.assertRaisesRegex(TypeError, "matching declarations"):
                    check_command(If(Boolean(True), true_branch, false_branch), self.env)
                with self.assertRaises(NameError):
                    self.env.lookup("x")

    def test_while_is_checked_once_without_running_the_loop(self) -> None:
        self.assertIsNone(check_command(While(Boolean(True), Skip()), self.env))
        self.env.declare("x", "Nat")
        check_command(While(
            GreaterThan(Variable("x"), Number(0)),
            Block(Sequence(
                Let("step", "Nat", Number(1)),
                Assign("x", Subtract(Variable("x"), Variable("step"))),
            )),
        ), self.env)
        with self.assertRaises(NameError):
            self.env.lookup("step")

    def test_while_checks_body_even_with_false_condition(self) -> None:
        self.env.declare("x", "Nat")
        with self.assertRaisesRegex(TypeError, "Assignment.*requires Nat"):
            check_command(While(Boolean(False), Assign("x", Boolean(True))), self.env)

    def test_while_rejects_unscoped_declarations(self) -> None:
        with self.assertRaisesRegex(TypeError, "local to a Block"):
            check_command(While(Boolean(False), Let("x", "Nat", Number(1))), self.env)
        with self.assertRaises(NameError):
            self.env.lookup("x")

    def test_repeat_requires_nat_count(self) -> None:
        for count in (Boolean(True), Boolean(False), Number(-1), Number(1.5)):
            with self.subTest(count=count):
                with self.assertRaises(TypeError):
                    check_command(Repeat(count, Skip()), self.env)

    def test_repeat_body_has_its_own_scope_even_without_block(self) -> None:
        self.env.declare("x", "Nat")
        command = Repeat(Number(3), Sequence(
            Shadow("x", "Bool", Boolean(True)),
            Let("local", "Bool", Not(Variable("x"))),
        ))
        check_command(command, self.env)
        self.assertEqual(self.env.lookup("x"), "Nat")
        with self.assertRaises(NameError):
            self.env.lookup("local")
        with self.assertRaises(RuntimeError):
            self.env.pop_scope()

    def test_repeat_body_is_checked_even_for_zero_iterations(self) -> None:
        with self.assertRaisesRegex(TypeError, "Return requires Nat"):
            check_command(Repeat(Number(0), Return(Boolean(False))), self.env)

    def test_return_requires_nat(self) -> None:
        self.env.declare("x", "Nat")
        self.env.declare("flag", "Bool")
        for expression in (Number(0), Add(Variable("x"), Number(1))):
            with self.subTest(expression=expression):
                check_command(Return(expression), self.env)
        for expression in (Boolean(False), Variable("flag"), Equal(Number(1), Number(1))):
            with self.subTest(expression=expression):
                with self.assertRaisesRegex(TypeError, "Return requires Nat, got Bool"):
                    check_command(Return(expression), self.env)

    def test_code_after_return_is_still_checked(self) -> None:
        with self.assertRaisesRegex(NameError, "missing"):
            check_command(Sequence(Return(Number(1)), Assign("missing", Number(2))), self.env)

    def test_complete_valid_program_with_loops_and_conditional(self) -> None:
        command = Sequence(
            Let("x", "Nat", Number(0)),
            Sequence(
                Repeat(Number(3), Assign("x", Add(Variable("x"), Number(1)))),
                Sequence(
                    While(LessThan(Variable("x"), Number(5)), Block(
                        Assign("x", Add(Variable("x"), Number(1)))
                    )),
                    If(Equal(Variable("x"), Number(5)), Return(Variable("x")), Return(Number(0))),
                ),
            ),
        )
        self.assertIsNone(check_command(command))
        runtime = Environment()
        self.assertEqual(execute_command(command, runtime), 5)

    def test_type_checking_does_not_mutate_runtime_values(self) -> None:
        runtime = Environment()
        runtime.declare("x", 42)
        self.env.declare("x", "Nat")
        check_command(Assign("x", Number(1)), self.env)
        self.assertEqual(runtime.lookup("x"), 42)

    def test_unsupported_commands(self) -> None:
        class UnknownCommand(Command):
            pass

        for command in (Command(), UnknownCommand(), Number(1), None):
            with self.subTest(command=command):
                with self.assertRaisesRegex(TypeError, "Unsupported command"):
                    check_command(command, self.env)


if __name__ == "__main__":
    unittest.main()
