"""Rule-space sweeps: Langton's lambda and census complexity statistics."""

from math import comb

from .engine import LifeLikeRule

__all__ = ["langton_lambda"]


def langton_lambda(rule):
    """Langton's lambda for a two-state outer-totalistic rule.

    Lambda is the fraction of the 2**9 Moore-neighbourhood configurations
    (centre cell plus eight neighbours) whose next state is alive.  A dead
    centre with ``k`` live neighbours is born for ``k`` in B and a live one
    survives for ``k`` in S; each count stands for ``C(8, k)`` configurations.
    Life (B3/S23) has lambda = (56 + 28 + 56) / 512 = 0.2734.
    """
    if not isinstance(rule, LifeLikeRule):
        raise TypeError("lambda is defined here for two-state life-like rules only")
    live = sum(comb(8, k) for k in rule.birth) + sum(comb(8, k) for k in rule.survive)
    return live / 512.0
