"""Unit tests for ScopeIMP's runtime lexical scopes."""

import unittest

from scopeimp.environment import Environment


class EnvironmentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = Environment()

    def test_initial_global_scope_is_empty(self) -> None:
        with self.assertRaisesRegex(NameError, "Undefined variable.*missing"):
            self.env.lookup("missing")

    def test_lookup_natural_numbers_and_booleans(self) -> None:
        for name, value in (("zero", 0), ("number", 42), ("yes", True), ("no", False)):
            with self.subTest(name=name):
                self.env.declare(name, value)
                result = self.env.lookup(name)
                self.assertEqual(result, value)
                self.assertIs(type(result), type(value))

    def test_environments_have_independent_global_scopes(self) -> None:
        self.env.declare("x", 1)
        with self.assertRaises(NameError):
            Environment().lookup("x")

    def test_nested_scope_can_access_enclosing_bindings(self) -> None:
        self.env.declare("global_value", 1)
        self.env.push_scope()
        self.env.declare("local_value", 2)
        self.env.push_scope()
        self.assertEqual(self.env.lookup("global_value"), 1)
        self.assertEqual(self.env.lookup("local_value"), 2)

    def test_popping_scope_discards_only_its_bindings(self) -> None:
        self.env.declare("x", 1)
        self.env.push_scope()
        self.env.declare("y", 2)
        self.env.push_scope()
        self.env.declare("z", 3)
        self.env.pop_scope()
        with self.assertRaises(NameError):
            self.env.lookup("z")
        self.assertEqual(self.env.lookup("y"), 2)
        self.env.pop_scope()
        with self.assertRaises(NameError):
            self.env.lookup("y")
        self.assertEqual(self.env.lookup("x"), 1)

    def test_new_scope_is_fresh_after_previous_scope_is_popped(self) -> None:
        self.env.push_scope()
        self.env.declare("local", 1)
        self.env.pop_scope()
        self.env.push_scope()
        with self.assertRaises(NameError):
            self.env.lookup("local")
        self.env.declare("local", 2)
        self.assertEqual(self.env.lookup("local"), 2)

    def test_assign_updates_current_binding(self) -> None:
        self.env.declare("x", 1)
        self.env.assign("x", 2)
        self.assertEqual(self.env.lookup("x"), 2)

    def test_assign_updates_enclosing_binding(self) -> None:
        self.env.declare("x", 1)
        self.env.push_scope()
        self.env.push_scope()
        self.env.assign("x", 2)
        self.env.pop_scope()
        self.env.pop_scope()
        self.assertEqual(self.env.lookup("x"), 2)

    def test_assign_updates_nearest_binding_only(self) -> None:
        self.env.declare("x", 1)
        self.env.push_scope()
        self.env.shadow("x", 2)
        self.env.push_scope()
        self.env.assign("x", 3)
        self.assertEqual(self.env.lookup("x"), 3)
        self.env.pop_scope()
        self.assertEqual(self.env.lookup("x"), 3)
        self.env.pop_scope()
        self.assertEqual(self.env.lookup("x"), 1)

    def test_assign_rejects_undefined_variable_without_creating_it(self) -> None:
        with self.assertRaisesRegex(NameError, "Undefined variable.*missing"):
            self.env.assign("missing", 1)
        with self.assertRaises(NameError):
            self.env.lookup("missing")

    def test_assignment_does_not_perform_static_type_checking(self) -> None:
        self.env.declare("x", 1)
        self.env.assign("x", False)
        self.assertIs(self.env.lookup("x"), False)

    def test_declare_rejects_duplicate_in_current_scope(self) -> None:
        self.env.declare("x", 0)
        with self.assertRaisesRegex(ValueError, "already declared"):
            self.env.declare("x", 2)
        self.assertEqual(self.env.lookup("x"), 0)

    def test_declare_rejects_binding_in_any_enclosing_scope(self) -> None:
        self.env.declare("x", False)
        self.env.push_scope()
        self.env.push_scope()
        with self.assertRaisesRegex(ValueError, "already declared"):
            self.env.declare("x", 2)
        self.assertIs(self.env.lookup("x"), False)

    def test_shadow_hides_enclosing_binding_until_scope_is_popped(self) -> None:
        self.env.declare("x", 1)
        self.env.push_scope()
        self.env.shadow("x", False)
        self.assertIs(self.env.lookup("x"), False)
        self.env.pop_scope()
        self.assertEqual(self.env.lookup("x"), 1)

    def test_shadow_finds_binding_beyond_immediate_parent(self) -> None:
        self.env.declare("x", 1)
        self.env.push_scope()
        self.env.push_scope()
        self.env.shadow("x", 2)
        self.assertEqual(self.env.lookup("x"), 2)

    def test_shadow_can_be_repeated_in_deeper_scopes(self) -> None:
        self.env.declare("x", 1)
        self.env.push_scope()
        self.env.shadow("x", 2)
        self.env.push_scope()
        self.env.shadow("x", 3)
        self.assertEqual(self.env.lookup("x"), 3)
        self.env.pop_scope()
        self.assertEqual(self.env.lookup("x"), 2)
        self.env.pop_scope()
        self.assertEqual(self.env.lookup("x"), 1)

    def test_shadow_rejects_undefined_name(self) -> None:
        self.env.push_scope()
        with self.assertRaisesRegex(NameError, "no enclosing binding"):
            self.env.shadow("missing", 1)
        with self.assertRaises(NameError):
            self.env.lookup("missing")

    def test_shadow_rejects_current_binding_even_with_enclosing_binding(self) -> None:
        self.env.declare("x", 1)
        self.env.push_scope()
        self.env.shadow("x", 2)
        with self.assertRaisesRegex(ValueError, "current scope"):
            self.env.shadow("x", 3)
        self.assertEqual(self.env.lookup("x"), 2)

    def test_shadow_rejects_binding_only_in_current_scope(self) -> None:
        self.env.push_scope()
        self.env.declare("x", 1)
        with self.assertRaisesRegex(ValueError, "current scope"):
            self.env.shadow("x", 2)
        self.assertEqual(self.env.lookup("x"), 1)

    def test_shadow_cannot_create_a_binding_in_global_scope(self) -> None:
        with self.assertRaisesRegex(NameError, "no enclosing binding"):
            self.env.shadow("x", 1)
        with self.assertRaises(NameError):
            self.env.lookup("x")

    def test_pop_rejects_removal_of_global_scope_and_preserves_bindings(self) -> None:
        self.env.declare("x", 1)
        with self.assertRaisesRegex(RuntimeError, "global scope"):
            self.env.pop_scope()
        self.assertEqual(self.env.lookup("x"), 1)
        self.env.push_scope()
        self.env.pop_scope()
        with self.assertRaises(RuntimeError):
            self.env.pop_scope()


if __name__ == "__main__":
    unittest.main()
