"""Run the required example source files through the pipeline and CLI."""

import math
from pathlib import Path
import subprocess
import sys
import unittest

from scopeimp.runner import ScopeIMPError, run_file


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = PROJECT_ROOT / "examples"


class ExampleProgramTests(unittest.TestCase):
    def test_addition(self) -> None:
        for m, n in ((0, 0), (0, 1), (1, 0), (1, 1), (7, 5), (100, 250)):
            with self.subTest(m=m, n=n):
                result = run_file(EXAMPLES / "addition.scope", {"m": m, "n": n})
                self.assertEqual(result, m + n)
                self.assertIs(type(result), int)

    def test_half_with_zero_one_odd_and_even_inputs(self) -> None:
        for n in (*range(21), 100, 101, 1000, 1001):
            with self.subTest(n=n):
                self.assertEqual(run_file(EXAMPLES / "half.scope", {"n": n}), n // 2)

    def test_factorial(self) -> None:
        for n in (0, 1, 2, 3, 5, 7, 10, 20):
            with self.subTest(n=n):
                self.assertEqual(run_file(EXAMPLES / "factorial.scope", {"n": n}), math.factorial(n))

    def test_fibonacci_starts_at_zero(self) -> None:
        expected_values = (0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144)
        for n, expected in enumerate(expected_values):
            with self.subTest(n=n):
                self.assertEqual(run_file(EXAMPLES / "fibonacci.scope", {"n": n}), expected)

    def test_fibonacci_larger_inputs(self) -> None:
        for n, expected in ((20, 6765), (30, 832040), (50, 12586269025)):
            with self.subTest(n=n):
                self.assertEqual(run_file(EXAMPLES / "fibonacci.scope", {"n": n}), expected)

    def test_shadowing_restores_the_outer_natural_value(self) -> None:
        # run_file includes static checking: x must be Bool at the if and Nat at return.
        result = run_file(EXAMPLES / "shadowing.scope")
        self.assertEqual(result, 7)
        self.assertIs(type(result), int)

    def test_required_external_inputs_cannot_be_omitted(self) -> None:
        for filename, inputs in (
            ("addition.scope", {}), ("addition.scope", {"m": 1}),
            ("half.scope", {}), ("factorial.scope", {}), ("fibonacci.scope", {}),
        ):
            with self.subTest(filename=filename, inputs=inputs):
                with self.assertRaisesRegex(ScopeIMPError, "Undeclared variable") as caught:
                    run_file(EXAMPLES / filename, inputs)
                self.assertEqual(caught.exception.stage, "type")

    def test_examples_through_actual_cli_including_zero_and_one(self) -> None:
        cases = (
            ("addition.scope", {"m": 0, "n": 0}, 0),
            ("addition.scope", {"m": 1, "n": 1}, 2),
            ("addition.scope", {"m": 7, "n": 5}, 12),
            ("half.scope", {"n": 0}, 0),
            ("half.scope", {"n": 1}, 0),
            ("half.scope", {"n": 9}, 4),
            ("factorial.scope", {"n": 0}, 1),
            ("factorial.scope", {"n": 1}, 1),
            ("factorial.scope", {"n": 5}, 120),
            ("fibonacci.scope", {"n": 0}, 0),
            ("fibonacci.scope", {"n": 1}, 1),
            ("fibonacci.scope", {"n": 10}, 55),
            ("shadowing.scope", {}, 7),
        )
        for filename, inputs, expected in cases:
            with self.subTest(filename=filename, inputs=inputs):
                arguments = [sys.executable, "-B", "main.py", f"examples/{filename}"]
                for name, value in inputs.items():
                    arguments.extend(["--input", f"{name}={value}"])
                completed = subprocess.run(
                    arguments, cwd=PROJECT_ROOT, capture_output=True, text=True, timeout=10,
                )
                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertEqual(completed.stderr, "")
                self.assertEqual(completed.stdout, f"{expected}\n")


if __name__ == "__main__":
    unittest.main()
