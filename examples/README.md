# ScopeIMP example programs

Run these commands from the repository directory. Inputs are supplied by the
existing CLI as named global `Nat` variables; the source files must not redeclare
them with `let`.

| Program | Inputs | Result | Method and language features |
| --- | --- | --- | --- |
| `addition.scope` | `m`, `n` | `m + n` | Variable references, addition, and return. |
| `half.scope` | `n` | Floor of `n / 2` | A `while` loop removes pairs and counts them using comparison, subtraction, and assignment. No division operator is used. |
| `factorial.scope` | `n` | `n!` | Bounded `repeat` multiplies factors from 1 through `n`. Starting at 1 makes `0!` and `1!` equal to 1. |
| `fibonacci.scope` | `n` | `F(n)`, with `F(0)=0`, `F(1)=1` | Bounded `repeat` advances a pair of consecutive Fibonacci numbers. A fresh block-local temporary preserves their sum during assignment. |
| `shadowing.scope` | None | `7` | Nested blocks shadow an outer `Nat` with a `Bool`, then shadow that `Bool` with another `Nat`. Local updates preserve the original value. An `if` verifies that the Boolean binding is visible again after the innermost block. |

Representative CLI checks:

| Command | Expected stdout |
| --- | --- |
| `python -B main.py examples/addition.scope --input m=7 --input n=5` | `12` |
| `python -B main.py examples/half.scope --input n=9` | `4` |
| `python -B main.py examples/factorial.scope --input n=5` | `120` |
| `python -B main.py examples/fibonacci.scope --input n=10` | `55` |
| `python -B main.py examples/shadowing.scope` | `7` |

All commands should exit with status 0 and produce no stderr output.

Boundary results are addition `(0,0) -> 0` and `(1,1) -> 2`, half `0 -> 0`
and `1 -> 0`, factorial `0 -> 1` and `1 -> 1`, and Fibonacci `0 -> 0` and
`1 -> 1`. Automated tests cover these boundaries through both `run_file` and
the actual CLI, as well as additional odd/even and larger input cases.

```powershell
python -B -m unittest discover -s tests -p test_examples.py -v
python -B -m unittest discover -s tests
```
