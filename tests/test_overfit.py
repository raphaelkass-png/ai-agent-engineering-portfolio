"""Tests for the overfitting checks: formulas against the published example, PBO on noise and on a real edge."""
import numpy as np
import pytest

from stats import overfit as ov


def test_single_trial_has_no_selection_bias():
    assert ov.expected_max_z(1) == 0.0
    assert ov.min_backtest_years(1, 1.0) == 0.0


def test_minbtl_matches_published_example():
    # Bailey et al.: with ~5 years of data, no more than ~45 independent variants for a Sharpe of 1.
    assert ov.min_backtest_years(45, 1.0) == pytest.approx(5.0, abs=0.15)
    assert ov.max_trials_for(5.0, 1.0) in range(40, 51)


def test_expected_max_grows_with_trials_and_shrinks_with_years():
    assert ov.expected_max_sharpe(100, 4) > ov.expected_max_sharpe(10, 4)
    assert ov.expected_max_sharpe(100, 16) == pytest.approx(ov.expected_max_sharpe(100, 4) / 2)
    with pytest.raises(ValueError):
        ov.min_backtest_years(10, 0)


def test_pbo_noise_is_about_half():
    # One draw is noisy (the splits overlap heavily); averaged over draws, pure noise gives about 0.5.
    vals = []
    for seed in range(20):
        res = ov.pbo(np.random.default_rng(seed).normal(0, 0.01, size=(800, 20)), n_blocks=10)
        vals.append(res["pbo"])
    assert res["splits"] == 252
    assert 0.38 <= float(np.mean(vals)) <= 0.62


def test_pbo_real_edge_is_low():
    rng = np.random.default_rng(2)
    m = rng.normal(0, 0.01, size=(1600, 20))
    m[:, 7] += 0.004                              # one variant with a large true edge
    res = ov.pbo(m, n_blocks=10)
    assert res["pbo"] < 0.05
    assert res["median_oos_rank"] > 0.9


def test_pbo_rejects_bad_input():
    with pytest.raises(ValueError):
        ov.pbo(np.zeros((100, 1)))
    with pytest.raises(ValueError):
        ov.pbo(np.full((100, 3), np.nan))
    with pytest.raises(ValueError):
        ov.pbo(np.zeros((100, 3)), n_blocks=5)


def test_effective_trials_counts_copies_once():
    rng = np.random.default_rng(3)
    base = rng.normal(size=(500, 3))
    copies = np.column_stack([base, base + rng.normal(scale=1e-6, size=base.shape)])
    assert ov.effective_trials(copies) == pytest.approx(3, abs=0.3)

