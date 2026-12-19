"""Rule-space sweeps: Langton's lambda and census complexity statistics."""

from math import comb

from .engine import LifeLikeRule

__all__ = ["langton_lambda", "random_rules", "run_sweep", "COLUMNS", "write_csv"]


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


def random_rules(count, seed=1):
    """``count`` distinct random B/S rules (no B0) spread across lambda.

    Each rule first draws a fill probability q uniformly, then includes every
    birth count 1..8 and survival count 0..8 with probability q, so the sample
    covers sparse and dense rule tables rather than clustering at lambda 0.5.
    """
    import random
    rng = random.Random(seed)
    rules, seen = [], set()
    attempts = 0
    while len(rules) < count and attempts < count * 50:
        attempts += 1
        q = rng.random()
        birth = [k for k in range(1, 9) if rng.random() < q]
        survive = [k for k in range(0, 9) if rng.random() < q]
        rule = LifeLikeRule(birth, survive)
        if rule.notation not in seen:
            seen.add(rule.notation)
            rules.append(rule)
    return rules


def run_sweep(rules, width=48, height=48, density=0.35, seed=1, generations=300,
              soups=2):
    """Census every rule and return one row per rule, sorted by lambda.

    Each row holds ``rule`` (notation), ``lambda``, the census complexity
    fields (objects, diversity, entropy, classified, max_period) and
    ``final_population``.  The same soup seeds are used for every rule, so
    rows differ only by the rule.
    """
    from . import census
    rows = []
    done = set()
    for rule in rules:
        if rule.notation in done:      # "seeds" and "B2/S" are the same rule
            continue
        done.add(rule.notation)
        tally, stats = census.soup_census(rule, width, height, density, seed,
                                          generations, soups)
        row = {"rule": rule.notation, "lambda": round(langton_lambda(rule), 4)}
        row.update(census.complexity(tally, stats))
        row["final_population"] = stats["final_population"]
        rows.append(row)
    rows.sort(key=lambda r: (r["lambda"], r["rule"]))
    return rows


COLUMNS = ("rule", "lambda", "objects", "diversity", "entropy", "classified",
           "max_period", "final_population")


def write_csv(path, rows):
    """Write sweep rows as CSV with a header line (columns in COLUMNS order)."""
    import csv
    with open(path, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(COLUMNS)
        for r in rows:
            writer.writerow([r[c] for c in COLUMNS])
