"""Runtime bindings and nested lexical scopes for ScopeIMP."""

RuntimeValue = int | bool


class Environment:
    """Store natural-number and Boolean values in a stack of scopes.

    The global scope is first and the current scope is last. Declared types
    are handled separately by the static type checker.
    """

    def __init__(self) -> None:
        """Start with one empty global scope."""
        self._scopes: list[dict[str, RuntimeValue]] = [{}]

    def push_scope(self) -> None:
        """Enter a fresh scope while retaining access to enclosing bindings."""
        self._scopes.append({})

    def pop_scope(self) -> None:
        """Discard the current scope; the global scope cannot be removed."""
        if len(self._scopes) == 1:
            raise RuntimeError("Cannot remove the global scope.")
        self._scopes.pop()

    def lookup(self, name: str) -> RuntimeValue:
        """Return the nearest binding, or raise NameError if none exists."""
        for scope in reversed(self._scopes):
            if name in scope:
                return scope[name]
        raise NameError(f"Undefined variable: {name!r}.")

    def assign(self, name: str, value: RuntimeValue) -> None:
        """Update the nearest binding without creating a new variable."""
        for scope in reversed(self._scopes):
            if name in scope:
                scope[name] = value
                return
        raise NameError(f"Undefined variable: {name!r}.")

    def declare(self, name: str, value: RuntimeValue) -> None:
        """Create a local binding only when the name is unused in all scopes."""
        if any(name in scope for scope in self._scopes):
            raise ValueError(f"Variable {name!r} is already declared in an active scope.")
        self._scopes[-1][name] = value

    def shadow(self, name: str, value: RuntimeValue) -> None:
        """Create a local binding that explicitly hides an enclosing binding."""
        if name in self._scopes[-1]:
            raise ValueError(f"Variable {name!r} is already declared in the current scope.")
        if not any(name in scope for scope in self._scopes[:-1]):
            raise NameError(f"Cannot shadow {name!r}: no enclosing binding exists.")
        self._scopes[-1][name] = value
