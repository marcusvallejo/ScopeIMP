# ScopeIMP

ScopeIMP is a small Python interpreter with natural numbers (`Nat`), Booleans
(`Bool`), nested lexical scopes, explicit shadowing, and repetition. It uses
only the Python standard library. Use Python 3.10 or later.

## Run a source file

From the repository directory:

```powershell
python main.py examples/multiply.scopeimp --input lhs=6 --input rhs=7
```

This prints `42`. `--input NAME=NAT` can be repeated to supply multiple inputs.
Run `python main.py --help` for usage. The CLI prints just the result to stdout
on success and returns exit status 0. Errors go to stderr with a nonzero status.
Source files are read as UTF-8, with an optional byte-order mark.

The example uses the existing language syntax:

```text
let total: Nat = 0;
repeat (rhs) {
    let amount: Nat = lhs;
    total := total + amount;
}
return total;
```

The addition, halving, factorial, Fibonacci, and shadowing programs are described
in [examples/README.md](examples/README.md), with commands and expected results.

## Run source text from Python

```python
from scopeimp.runner import run_file, run_source

result = run_source("return x * 2;", inputs={"x": 5})
assert result == 10

result = run_source("return x + y;", inputs={"x": 3, "y": 4})
assert result == 7

result = run_file("examples/multiply.scopeimp", inputs={"lhs": 6, "rhs": 7})
assert result == 42
```

Inputs are named variables already declared in the global scope. Their names
must be valid ScopeIMP identifiers and cannot be keywords; their values must
be non-negative Python integers. Boolean values are rejected as inputs even
though Python treats `bool` as an `int` subclass. Each input is declared as
`Nat` in the type environment and receives its supplied value in the runtime
environment. No new input statement or function has been added to the language.

Programs may assign to input variables, or explicitly shadow them in an inner
block. A `let` cannot redeclare an input name while its global binding is active.
Assignments affect only the fresh runtime environment, not the input dictionary
passed by the caller. Every run uses independent environments.

## Execution pipeline and errors

```text
source text -> lexer tokens -> parser AST -> static type checking -> execution -> Nat result
```

`run_source` validates inputs, calls the existing lexer and parser, seeds a
separate type environment with input declarations, and checks the whole AST.
Only after checking succeeds does it create the runtime environment and invoke
the interpreter. The result must be an actual non-negative integer. If execution
finishes without reaching a `return`, the runner reports a runtime error rather
than inventing a default result. The checker does not prove that every execution
path returns, so this final check is necessary.

Failures raise `ScopeIMPError`, whose `stage` is `input`, `syntax`, `type`,
`runtime`, or `file`. The message retains the underlying explanation, including
lexer/parser line and column information. File execution adds the source path.
The original exception is retained as the cause when one is available.

```python
from scopeimp.runner import ScopeIMPError, run_source

try:
    run_source("let x: Nat = 1; x = true; return x;")
except ScopeIMPError as error:
    print(error)  # Type error: Assignment to 'x' requires Nat, got Bool.
```

## Syntax and component differences

- Source keywords are case-sensitive. Write `Nat`, `Bool`, `true`, `false`,
  `and`, `or`, and `not`. Comments start with `#`.
- Simple statements end with `;`. Conditions and repeat counts are enclosed
  in parentheses; conditional branches and loop bodies use braces. An `if`
  requires an `else`. Assignment accepts `=` or `:=`; equality uses `==`.
- The parser translates `!=`, `<=`, and `>=` into combinations of existing
  `Not`, `Equal`, `GreaterThan`, and `LessThan` nodes. No new AST nodes are needed.
- The low-level interpreter accepts Boolean returns and assignments without
  consulting declared types. The static checker rejects Boolean returns and
  incompatible assignments, so the runner always checks before executing.
- The type checker accepts `nat`, `int`, and `bool` as aliases when checking ASTs
  constructed directly in Python. Source declarations must use `Nat` or `Bool`,
  as required by the lexer and parser.
- Static checking visits all branches, operands, loop bodies, and code after a
  return. Runtime execution selects a branch and short-circuits Boolean operators.
  This means a runtime-skipped expression can still contain a static error.
- The checker has conservative rules for declarations in unbraced control-flow
  bodies. The source parser already requires braced bodies, which avoids those
  discrepancies for source programs.
- Repeat iterations create a local scope in addition to the scope of their
  parsed block body. Both are removed on normal completion, return, or error.
- The checker does not prove termination. A `while` loop can run indefinitely.
  Deeply nested trees or very long command sequences can reach Python's recursion
  limit in the existing checker or interpreter. Very large decimal CLI inputs
  or printed results are also subject to Python's decimal conversion limit.

## Tests

```powershell
python -B -m unittest discover -s tests -v
```

The suite includes complete source-to-result programs and CLI subprocess tests,
as well as unit tests for the AST's consumers and each language stage.
