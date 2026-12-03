"""Complete source-to-result programs and command-line execution tests."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scopeimp.runner import ScopeIMPError, run_file, run_source


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class SourceIntegrationTests(unittest.TestCase):
    def test_basic_arithmetic_and_saturating_subtraction(self) -> None:
        self.assertEqual(run_source("let x: Nat = 2 + 3 * 4; return x;"), 14)
        self.assertEqual(run_source("return 2 - 5 + 3;"), 3)
        result = run_source("return 0;")
        self.assertEqual(result, 0)
        self.assertIs(type(result), int)

    def test_nested_blocks_and_outer_variable_updates(self) -> None:
        source = """let result: Nat = 1;
{
    let local: Nat = 2;
    { let deeper: Nat = 3; result = result + local * deeper; }
}
return result;
"""
        self.assertEqual(run_source(source), 7)

    def test_explicit_shadowing_preserves_outer_binding(self) -> None:
        source = """let x: Nat = 5;
let result: Nat = 0;
{
    shadow x: Nat = x + 1;
    x := x * 2;
    result = x;
}
return result + x;
"""
        self.assertEqual(run_source(source), 17)

    def test_shadowing_can_change_type(self) -> None:
        source = """let x: Nat = 5;
{ shadow x: Bool = x == 5; if (x) {skip;} else {skip;} }
return x;
"""
        self.assertEqual(run_source(source), 5)

    def test_conditionals_boolean_operators_and_comparisons(self) -> None:
        source = """if (not (x == y) and x >= y or false) {
    return x;
} else {
    if (x <= y) { return y; } else { return 0; }
}
"""
        self.assertEqual(run_source(source, {"x": 7, "y": 3}), 7)
        self.assertEqual(run_source(source, {"x": 2, "y": 9}), 9)
        self.assertEqual(run_source(source, {"x": 4, "y": 4}), 4)

    def test_while_loop(self) -> None:
        source = """let total: Nat = 0;
while (n > 0) { total := total + n; n := n - 1; }
return total;
"""
        self.assertEqual(run_source(source, {"n": 5}), 15)
        self.assertEqual(run_source(source, {"n": 0}), 0)

    def test_repeat_evaluates_count_once_and_uses_fresh_locals(self) -> None:
        source = """let total: Nat = 0;
repeat (n) { let step: Nat = 2; total = total + step; n = 0; }
return total;
"""
        self.assertEqual(run_source(source, {"n": 3}), 6)
        self.assertEqual(run_source(source, {"n": 0}), 0)

    def test_return_exits_nested_loops_and_blocks(self) -> None:
        source = """while (true) {
    repeat (3) {
        { let local: Nat = 7; return local; }
    }
}
return 0;
"""
        self.assertEqual(run_source(source), 7)

    def test_single_and_multiple_named_inputs(self) -> None:
        self.assertEqual(run_source("return x * 2;", {"x": 5}), 10)
        self.assertEqual(run_source("return x + y;", {"x": 3, "y": 4}), 7)
        self.assertEqual(run_source("return _n2;", {"_n2": 0}), 0)

    def test_inputs_are_not_modified_and_runs_are_independent(self) -> None:
        inputs = {"x": 3}
        self.assertEqual(run_source("x = x + 1; return x;", inputs), 4)
        self.assertEqual(inputs, {"x": 3})
        self.assertEqual(run_source("return x;", inputs), 3)
        with self.assertRaisesRegex(ScopeIMPError, "Undeclared variable.*x"):
            run_source("return x;")

    def test_input_names_follow_scopeimp_identifier_rules(self) -> None:
        for name in ("", "let", "Nat", "true", "bad-name", "3x", "x ", "x#comment", 1):
            with self.subTest(name=name):
                with self.assertRaises(ScopeIMPError) as caught:
                    run_source("return 0;", {name: 1})
                self.assertEqual(caught.exception.stage, "input")

    def test_inputs_reject_booleans_negatives_and_other_types(self) -> None:
        for value in (True, False, -1, 1.5, "3", None):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ScopeIMPError, "Input 'x'.*non-negative integer") as caught:
                    run_source("return x;", {"x": value})
                self.assertEqual(caught.exception.stage, "input")

    def test_input_container_and_source_must_have_correct_types(self) -> None:
        with self.assertRaisesRegex(ScopeIMPError, "mapping"):
            run_source("return 0;", [1, 2])
        with self.assertRaisesRegex(ScopeIMPError, "Source must be a string"):
            run_source(None)

    def test_input_redeclaration_is_rejected_but_inner_shadow_is_allowed(self) -> None:
        with self.assertRaisesRegex(ScopeIMPError, "already declared"):
            run_source("let x: Nat = 1; return x;", {"x": 3})
        source = "{shadow x: Nat = x + 1; return x;}"
        self.assertEqual(run_source(source, {"x": 3}), 4)

    def test_invalid_type_assignment_prevents_runtime_creation_and_execution(self) -> None:
        source = "let x: Nat = 1; x = true; return x;"
        with patch("scopeimp.runner.Environment") as runtime, patch("scopeimp.runner.execute_command") as execute:
            with self.assertRaisesRegex(ScopeIMPError, "Type error: Assignment.*requires Nat, got Bool") as caught:
                run_source(source)
            runtime.assert_not_called()
            execute.assert_not_called()
        self.assertEqual(caught.exception.stage, "type")
        self.assertIsInstance(caught.exception.__cause__, TypeError)

    def test_error_in_unexecuted_code_still_prevents_execution(self) -> None:
        source = "return 1; let x: Nat = true;"
        with patch("scopeimp.runner.execute_command") as execute:
            with self.assertRaisesRegex(ScopeIMPError, "Type error"):
                run_source(source)
            execute.assert_not_called()

    def test_undeclared_variables_and_invalid_shadowing_are_type_errors(self) -> None:
        for source in (
            "return missing;",
            "{shadow missing: Nat = 1;} return 0;",
            "let x: Nat = 1; {let x: Nat = 2;} return x;",
        ):
            with self.subTest(source=source):
                with self.assertRaises(ScopeIMPError) as caught:
                    run_source(source)
                self.assertEqual(caught.exception.stage, "type")

    def test_lexical_and_parse_errors_preserve_source_positions(self) -> None:
        for source, position in (("return @;", "line 1, column 8"), ("\nreturn ;", "line 2, column 8")):
            with self.subTest(source=source):
                with self.assertRaisesRegex(ScopeIMPError, position) as caught:
                    run_source(source)
                self.assertEqual(caught.exception.stage, "syntax")

    def test_boolean_return_is_rejected_before_execution(self) -> None:
        with patch("scopeimp.runner.execute_command") as execute:
            with self.assertRaisesRegex(ScopeIMPError, "Return requires Nat, got Bool"):
                run_source("return false;")
            execute.assert_not_called()

    def test_missing_return_is_reported_at_runtime(self) -> None:
        for source in ("", "skip;", "let x: Nat = 1;", "if (false) {return 1;} else {skip;}"):
            with self.subTest(source=source):
                with self.assertRaisesRegex(ScopeIMPError, "without returning a Nat") as caught:
                    run_source(source)
                self.assertEqual(caught.exception.stage, "runtime")

    def test_runtime_failures_are_labelled_and_keep_original_cause(self) -> None:
        failure = RuntimeError("execution failed")
        with patch("scopeimp.runner.execute_command", side_effect=failure):
            with self.assertRaisesRegex(ScopeIMPError, "Runtime error: execution failed") as caught:
                run_source("return 1;")
        self.assertIs(caught.exception.__cause__, failure)

    def test_result_validation_rejects_non_nat_interpreter_results(self) -> None:
        for value in (True, False, -1, "1", 1.5):
            with self.subTest(value=value):
                with patch("scopeimp.runner.execute_command", return_value=value):
                    with self.assertRaisesRegex(ScopeIMPError, "Program must return a non-negative integer"):
                        run_source("return 1;")

    def test_file_execution_and_optional_utf8_bom(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source with spaces.scopeimp"
            for encoding in ("utf-8", "utf-8-sig"):
                with self.subTest(encoding=encoding):
                    path.write_text("return n + 1;", encoding=encoding)
                    self.assertEqual(run_file(path, {"n": 4}), 5)
                    self.assertEqual(run_file(str(path), {"n": 0}), 1)

    def test_file_errors_and_source_error_context(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "program.scopeimp"
            with self.assertRaisesRegex(ScopeIMPError, "Cannot read") as caught:
                run_file(path)
            self.assertEqual(caught.exception.stage, "file")
            path.write_bytes(b"\xff\xfe")
            with self.assertRaises(ScopeIMPError) as caught:
                run_file(path)
            self.assertEqual(caught.exception.stage, "file")
            path.write_text("return ;", encoding="utf-8")
            with self.assertRaises(ScopeIMPError) as caught:
                run_file(path)
            self.assertEqual(caught.exception.stage, "syntax")
            self.assertIn(str(path), str(caught.exception))
            self.assertIn("line 1, column 8", str(caught.exception))

    def test_documented_example(self) -> None:
        path = PROJECT_ROOT / "examples" / "multiply.scopeimp"
        self.assertEqual(run_file(path, {"lhs": 6, "rhs": 7}), 42)
        self.assertEqual(run_file(path, {"lhs": 6, "rhs": 0}), 0)


class CommandLineIntegrationTests(unittest.TestCase):
    def _run_cli(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-B", str(PROJECT_ROOT / "main.py"), *arguments],
            cwd=PROJECT_ROOT, capture_output=True, text=True, timeout=10,
        )

    def test_cli_runs_source_file_with_multiple_inputs(self) -> None:
        result = self._run_cli("examples/multiply.scopeimp", "--input", "lhs=6", "--input", "rhs=7")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "42\n")
        self.assertEqual(result.stderr, "")

    def test_cli_accepts_source_path_with_spaces_and_zero_result(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source with spaces.scopeimp"
            path.write_text("return 0;", encoding="utf-8")
            result = self._run_cli(str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "0\n")

    def test_cli_reports_syntax_type_and_runtime_errors_without_tracebacks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.scopeimp"
            for source, message in (
                ("return @;", "Syntax error"),
                ("return ;", "Syntax error"),
                ("let x: Nat = 1; x = true; return x;", "Type error"),
                ("skip;", "Runtime error"),
            ):
                with self.subTest(source=source):
                    path.write_text(source, encoding="utf-8")
                    result = self._run_cli(str(path))
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "")
                    self.assertIn(message, result.stderr)
                    self.assertIn(str(path), result.stderr)
                    self.assertNotIn("Traceback", result.stderr)

    def test_cli_reports_missing_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.scopeimp"
            result = self._run_cli(str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("File error", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_cli_rejects_invalid_or_duplicate_inputs(self) -> None:
        for arguments in (
            ("--input", "lhs=-1"), ("--input", "lhs=true"),
            ("--input", "lhs=1.5"), ("--input", "lhs"),
            ("--input", "lhs=1", "--input", "lhs=2"),
            ("--input", "let=1"),
        ):
            with self.subTest(arguments=arguments):
                result = self._run_cli("examples/multiply.scopeimp", *arguments)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)

    def test_cli_requires_file_and_provides_help(self) -> None:
        result = self._run_cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage:", result.stderr)
        result = self._run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("--input", result.stdout)


if __name__ == "__main__":
    unittest.main()
