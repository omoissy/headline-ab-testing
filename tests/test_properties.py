"""Property-based tests: random inputs, checked against an independent reference or a
rule that must always hold. Fixed examples live in test_stats.py and test_js_parity.py."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, assume, given, settings
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays
from statsmodels.stats.multitest import multipletests

from abtest import frequentist as fq
from abtest import simulate
from abtest.readout import analyze

ROOT = Path(__file__).resolve().parents[1]

# --- multiple-testing decisions -------------------------------------------------------

# p-values with ties, exact 0 and exact 1, in families of 1 to 8 comparisons.
P_VALUES = st.one_of(st.sampled_from([0.0, 0.01, 0.0125, 0.025, 0.05, 1.0]),
                     st.floats(0, 1, allow_nan=False))
FAMILIES = st.integers(1, 8).flatmap(
    lambda m: arrays(float, st.tuples(st.integers(1, 20), st.just(m)), elements=P_VALUES))


@pytest.mark.parametrize("method", ["bonferroni", "holm", "fdr_bh"])
@given(pv=FAMILIES)
def test_vectorised_rejections_match_statsmodels(method, pv):
    ours = simulate.rejections(pv, method)
    ref = np.array([multipletests(row, alpha=0.05, method=method)[0] for row in pv])
    assert (ours == ref).all()


@given(pv=FAMILIES)
def test_rejections_are_nested(pv):
    """Bonferroni rejects a subset of Holm, which rejects a subset of BH, which rejects a
    subset of no correction."""
    none, bonf, holm, bh = (simulate.rejections(pv, m) for m in ("none", "bonferroni", "holm", "fdr_bh"))
    assert (bonf <= holm).all() and (holm <= bh).all() and (bh <= none).all()


# --- readout of a multi-arm test ------------------------------------------------------

ARM = st.integers(200, 20_000).flatmap(lambda n: st.tuples(st.integers(0, n // 10), st.just(n)))
ARMS = st.lists(ARM, min_size=2, max_size=6)


def arms_frame(arms):
    df = pd.DataFrame(arms, columns=["clicks", "impressions"])
    df.insert(0, "label", [chr(ord("A") + i) for i in range(len(df))])
    df["ctr"] = df["clicks"] / df["impressions"]
    df["is_control"] = df.index == 0
    return df


@settings(max_examples=60, deadline=None)
@given(arms=ARMS, phi=st.floats(1, 3))
def test_readout_invariants(arms, phi):
    res = analyze(arms_frame(arms), phi=phi, draws=4_000, seed=0)
    t = res["table"]
    trt = t[~t["is_control"]]
    assert t["p_best"].sum() == pytest.approx(1)
    assert (t["expected_loss"] >= 0).all()
    # A challenger with no clicks against a control with none has no defined p-value.
    p_raw, p_holm = trt["p_raw"].fillna(1), trt["p_holm"].fillna(1)
    assert (p_holm >= p_raw - 1e-12).all()
    assert (t["ctr_lo"] <= t["ctr"] + 1e-12).all() and (t["ctr"] <= t["ctr_hi"] + 1e-12).all()
    best = trt.loc[trt["label"] == res["best"]].iloc[0]
    assert best["ctr"] == trt["ctr"].max()
    if res["ship"]:                                 # the rule printed by the CLI, checked
        assert best["p_holm"] < 0.05 and best["lift"] > 0 and best["p_best"] >= 0.95


@settings(max_examples=40, deadline=None)
@given(arms=ARMS, data=st.data())
def test_readout_ignores_challenger_order(arms, data):
    """Listing the challengers in another order must not change the decision."""
    order = [0] + data.draw(st.permutations(range(1, len(arms))))
    a = analyze(arms_frame(arms), draws=4_000, seed=0)
    b = analyze(arms_frame([arms[i] for i in order]), draws=4_000, seed=0)
    # P(best) and expected loss are estimated from 4,000 posterior draws, and
    # reordering the arms changes which draws each arm gets. Only compare
    # decisions that are not within that sampling noise of a threshold.
    best = a["table"].set_index("label").loc[a["best"]]
    assume(abs(best["p_best"] - 0.95) > 0.02 and abs(best["expected_loss"] - 1e-4) > 5e-5)
    assert a["ship"] == b["ship"]
    assert sorted(a["table"]["p_holm"].dropna()) == pytest.approx(sorted(b["table"]["p_holm"].dropna()))


@settings(max_examples=40, deadline=None)
@given(arms=ARMS, phi=st.floats(1.01, 3))
def test_phi_never_strengthens_evidence(arms, phi):
    t1 = analyze(arms_frame(arms), draws=2_000)["table"]
    t2 = analyze(arms_frame(arms), phi=phi, draws=2_000)["table"]
    trt1, trt2 = t1[~t1["is_control"]], t2[~t2["is_control"]]
    assert (trt2["p_raw"].fillna(1).to_numpy() >= trt1["p_raw"].fillna(1).to_numpy() - 1e-12).all()


# --- browser port agrees with Python on random inputs ---------------------------------

@pytest.fixture(scope="module")
def js():
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    proc = subprocess.Popen(["node", str(ROOT / "tests" / "js_eval.mjs")], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, text=True)

    def call(fn, *args):
        proc.stdin.write(json.dumps({"fn": fn, "args": list(args)}) + "\n")
        proc.stdin.flush()
        return json.loads(proc.stdout.readline())

    yield call
    proc.stdin.close()
    proc.wait(timeout=10)


TWO_ARMS = st.tuples(ARM, ARM).filter(lambda a: a[0][0] > 0 and a[1][0] > 0)


@settings(max_examples=100, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(arms=TWO_ARMS, phi=st.floats(1, 3))
def test_js_matches_python_on_random_two_arm_tests(js, arms, phi):
    (ct, nt), (cc, nc) = arms
    assert js("wilson", ct, nt) == pytest.approx(fq.wilson_ci(ct, nt), rel=1e-6, abs=1e-12)
    z, p = fq.two_proportion_ztest(ct, nt, cc, nc)
    out = js("zTest", ct, nt, cc, nc)
    assert out["z"] == pytest.approx(z, rel=1e-9, abs=1e-12)
    assert out["p"] == pytest.approx(p, rel=1e-4, abs=1e-12)
    assert js("liftCI", ct, nt, cc, nc, 0.05, phi) == pytest.approx(fq.relative_lift_ci(ct, nt, cc, nc, phi=phi),
                                                                    rel=1e-6, abs=1e-6)


@settings(max_examples=100, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(pv=st.lists(st.floats(0, 1), min_size=1, max_size=8))
def test_js_holm_matches_statsmodels(js, pv):
    assert js("holm", pv) == pytest.approx(multipletests(pv, method="holm")[1], abs=1e-12)
