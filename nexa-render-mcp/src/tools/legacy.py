"""Expose the existing MCP parameter names while keeping Python identifiers in English."""
from __future__ import annotations

from functools import wraps
from inspect import Signature, signature
from typing import get_type_hints


def legacy_arguments(names: dict[str, str]):
    """Translate legacy wire keyword names at the tool boundary, not inside business logic."""
    if len(set(names.values())) != len(names):
        raise ValueError('legacy argument names must map one-to-one')

    def decorate(function):
        inverse = {english: legacy for legacy, english in names.items()}
        original = signature(function)
        hints = get_type_hints(function, include_extras=True)
        unknown = set(inverse) - set(original.parameters)
        if unknown:
            raise ValueError(f'unknown argument names: {sorted(unknown)}')
        published = [parameter.replace(name=inverse.get(parameter.name, parameter.name),
                                       annotation=hints.get(parameter.name, parameter.annotation))
                     for parameter in original.parameters.values()]

        @wraps(function)
        async def wrapper(**arguments):
            return await function(**{names.get(name, name): value for name, value in arguments.items()})

        # Legacy tools return unstructured MCP text; do not infer a new output schema.
        wrapper.__signature__ = original.replace(parameters=published, return_annotation=Signature.empty)
        return wrapper
    return decorate
