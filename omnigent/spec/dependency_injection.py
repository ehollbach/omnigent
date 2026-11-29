"""Inject per-call dependencies into decorated functions.

Callers enter a :func:`dependencies` scope with the instances they supply;
functions decorated with :func:`inject` receive any matching parameter from
that scope, so the parameter disappears from the call site.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

# Instances supplied by the innermost active ``dependencies`` scopes.
_active_dependencies: ContextVar[tuple[object, ...]] = ContextVar(
    "active_dependencies", default=()
)


@contextmanager
def dependencies(*instances: object) -> Iterator[None]:
    """Make ``instances`` available to :func:`inject`-decorated functions."""
    token = _active_dependencies.set(_active_dependencies.get() + instances)
    try:
        yield
    finally:
        _active_dependencies.reset(token)


def _annotation_matches(annotation: object, requirement: type | str) -> bool:
    """Return whether a parameter annotation names the required dependency."""
    # Annotations are strings under ``from __future__ import annotations``.
    if isinstance(requirement, str):
        return annotation == requirement
    return annotation is requirement or annotation == requirement.__name__


def _find_instance(requirement: type | str) -> object:
    """Return the innermost active instance matching ``requirement``."""
    for instance in reversed(_active_dependencies.get()):
        if isinstance(requirement, str):
            if any(cls.__name__ == requirement for cls in type(instance).__mro__):
                return instance
        elif isinstance(instance, requirement):
            return instance
    name = requirement if isinstance(requirement, str) else requirement.__name__
    raise LookupError(f"no active dependency of type {name!r}; wrap the call in dependencies(...)")


def inject(*requirements: type | str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Fill the parameters annotated with ``requirements`` from the active scope.

    Pass a class (``@inject(McpServerConfig)``) or, where importing the class
    would create a cycle, its name as a string (``@inject("EvaluationContext")``).
    Each parameter is matched by its annotation. A caller that passes the
    parameter explicitly keeps its value.
    """

    def decorator(function: Callable[..., Any]) -> Callable[..., Any]:
        signature = inspect.signature(function)
        injected_names: dict[str, type | str] = {}
        for requirement in requirements:
            matches = [
                name
                for name, parameter in signature.parameters.items()
                if _annotation_matches(parameter.annotation, requirement)
            ]
            if len(matches) != 1:
                raise TypeError(
                    f"{function.__qualname__} needs exactly one parameter annotated "
                    f"{requirement!r}; found {len(matches)}"
                )
            injected_names[matches[0]] = requirement

        @functools.wraps(function)
        def wrapper(*args: Any, **kwargs: Any) -> Any:  # type: ignore[explicit-any]
            supplied = signature.bind_partial(*args, **kwargs).arguments
            for name, requirement in injected_names.items():
                if name not in supplied:
                    kwargs[name] = _find_instance(requirement)
            return function(*args, **kwargs)

        return wrapper

    return decorator
