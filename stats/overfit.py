"""Overfitting checks for strategy / model search (standard-library plus numpy for PBO).

Two published checks from Bailey, Borwein, Lopez de Prado and Zhu:
- Minimum Backtest Length (MinBTL, SSRN 2507040): years of data needed before the best of N variants cannot reach a
  given annual Sharpe ratio by luck alone. MinBTL = (E[max of N standard normals] / Sharpe)^2.
- Probability of Backtest Overfitting (PBO, SSRN 2326253): combinatorially symmetric cross-validation on a
  time x variant return matrix; the chance that the in-sample best variant ranks below the median out of sample.

Design rule: this is a *report-only* check. It never changes a result; it adds a number that tells a reader how much
luck the search alone could explain.
"""
from __future__ import annotations

import itertools
import math
from statistics import NormalDist

EULER_GAMMA = 0.5772156649015329


# --------------------------------------------------------------------------- formulas

def expected_max_z(n_trials: float) -> float:
    """Approximate expected maximum of ``n_trials`` independent standard normals (0 for a single trial)."""
    if n_trials <= 1:
        return 0.0
    nd = NormalDist()
    return ((1 - EULER_GAMMA) * nd.inv_cdf(1 - 1 / n_trials)
            + EULER_GAMMA * nd.inv_cdf(1 - 1 / (n_trials * math.e)))


def expected_max_sharpe(n_trials: float, years: float) -> float:
    """Annual Sharpe the best of ``n_trials`` zero-edge variants shows by luck over ``years`` of data."""
    if years <= 0:
        raise ValueError("years must be positive")
    return expected_max_z(n_trials) / math.sqrt(years)


def min_backtest_years(n_trials: float, target_sharpe: float) -> float:
    """MinBTL: years needed so that luck alone is not expected to reach ``target_sharpe`` with ``n_trials``."""
    if target_sharpe <= 0:
        raise ValueError("target_sharpe must be positive")
    return (expected_max_z(n_trials) / target_sharpe) ** 2


def max_trials_for(years: float, target_sharpe: float) -> int:
    """Largest number of independent variants ``years`` of data supports at ``target_sharpe`` (inverse MinBTL)."""
    n = 1
    while n < 1_000_000 and min_backtest_years(n + 1, target_sharpe) <= years:
        n += 1
    return n


def pbo(matrix, n_blocks: int = 16) -> dict:
    """Probability of Backtest Overfitting by CSCV. ``matrix``: rows = periods (e.g. days), columns = variants.

    Rows are cut into ``n_blocks`` equal blocks (remainder dropped from the start); every half of the blocks is used
    once as in-sample. Returns pbo, the number of splits, and the median out-of-sample relative rank of the
    in-sample best (0.5 = no better than a random pick)."""
    import numpy as np
    m = np.asarray(matrix, dtype=float)
    if m.ndim != 2 or m.shape[1] < 2:
        raise ValueError("need a 2-D matrix with at least 2 variants")
    if n_blocks % 2 or n_blocks < 2:
        raise ValueError("n_blocks must be even and >= 2")
    if np.isnan(m).any():
        raise ValueError("matrix contains NaN; trim to the common span first")
    T, K = m.shape
    size = T // n_blocks
    if size < 2:
        raise ValueError("too few rows for this many blocks")
    m = m[T - size * n_blocks:]
    blocks = m.reshape(n_blocks, size, K)
    s1 = blocks.sum(axis=1)                     # per block, per variant
    s2 = (blocks ** 2).sum(axis=1)

    def sharpe(idx):
        n = size * len(idx)
        a, b = s1[list(idx)].sum(axis=0), s2[list(idx)].sum(axis=0)
        mean = a / n
        var = np.maximum((b - n * mean ** 2) / (n - 1), 1e-300)
        return mean / np.sqrt(var)

    logits, ranks = [], []
    all_blocks = set(range(n_blocks))
    for ins in itertools.combinations(range(n_blocks), n_blocks // 2):
        oos = tuple(sorted(all_blocks - set(ins)))
        sr_in, sr_out = sharpe(ins), sharpe(oos)
        best = int(np.argmax(sr_in))
        rank = int((sr_out < sr_out[best]).sum()) + 1          # 1 = worst .. K = best out of sample
        w = rank / (K + 1)
        logits.append(math.log(w / (1 - w)))
        ranks.append(w)
    logits_a = np.array(logits)
    return {"pbo": float((logits_a <= 0).mean()), "splits": len(logits), "median_oos_rank": float(np.median(ranks)),
            "variants": K, "rows_used": int(size * n_blocks)}


def effective_trials(matrix) -> float:
    """Rough number of independent variants: participation ratio of the correlation matrix's eigenvalues."""
    import numpy as np
    m = np.asarray(matrix, dtype=float)
    keep = m.std(axis=0) > 0
    m = m[:, keep]
    if m.shape[1] < 2:
        return float(m.shape[1])
    ev = np.clip(np.linalg.eigvalsh(np.corrcoef(m, rowvar=False)), 0, None)
    return float(ev.sum() ** 2 / (ev ** 2).sum())

