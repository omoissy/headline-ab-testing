"""Argument checks shared by the library and the CLI.

Each check raises ``ValueError`` with a message that names the argument, so a bad
value fails at the call instead of producing nan, inf or a deep traceback.
"""
from __future__ import annotations

import math


def _number(name: str, value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number, got {value!r}") from None


def open_unit(name: str, value: float) -> float:
    """``value`` must lie strictly between 0 and 1 (a rate, alpha or power)."""
    value = _number(name, value)
    if not 0 < value < 1:
        raise ValueError(f"{name} must be strictly between 0 and 1, got {value!r}")
    return value


def positive(name: str, value: float) -> float:
    """``value`` must be a finite number greater than 0."""
    value = _number(name, value)
    if not (math.isfinite(value) and value > 0):
        raise ValueError(f"{name} must be a finite number greater than 0, got {value!r}")
    return value


def relative_lift(name: str, value: float) -> float:
    """A relative lift must be finite, non-zero and above -100%."""
    value = _number(name, value)
    if not (math.isfinite(value) and value > -1 and value != 0):
        raise ValueError(f"{name} must be a non-zero relative lift above -1 (e.g. 0.10 for +10%), got {value!r}")
    return value


def beta_prior(prior) -> tuple[float, float]:
    """A Beta prior is exactly two positive numbers (a, b)."""
    prior = tuple(prior)
    if len(prior) != 2:
        raise ValueError(f"prior must be two numbers a,b (e.g. 1,1), got {len(prior)} value(s)")
    return positive("prior a", prior[0]), positive("prior b", prior[1])
