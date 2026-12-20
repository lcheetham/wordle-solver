"""Learn the cost-to-go curve f(H) from the solver's own games, then refit.

Round 0 is plain greedy entropy. Each later round fits f to the previous
round's games and plays again with expected-guesses scoring: a small
fixed-point loop (better solver -> better data about costs -> better f).

f is fitted only on games for even-indexed answers; the "held-out" column is
the odd-indexed half, so we can see whether f is just memorising.
"""
import json
import time

import numpy as np

from matrix import get_matrix
from simulate import eval_sets, summarise
from solver import PRIORS, WORDS, Solver
from wordle import HERE

ROUNDS = 4


class CostCurve:
    """Piecewise-linear f(H) through (0, 1) and binned means; linear past the last bin."""

    def __init__(self, xs, ys):
        self.xs, self.ys = np.asarray(xs, float), np.asarray(ys, float)
        self.slope = (self.ys[-1] - self.ys[-2]) / (self.xs[-1] - self.xs[-2])

    def __call__(self, H):
        out = np.interp(H, self.xs, self.ys)
        beyond = H > self.xs[-1]
        return np.where(beyond, self.ys[-1] + self.slope * (H - self.xs[-1]), out)

    def to_json(self):
        return {"xs": self.xs.tolist(), "ys": self.ys.tolist()}


def fit_cost_curve(trace, width=0.25, min_count=10):
    H = np.array([t[0] for t in trace])
    y = np.array([t[1] for t in trace], dtype=float)
    # H = 0 means one candidate left: guess it, done in exactly 1. That's the anchor.
    xs, ys = [0.0], [1.0]
    pos = H > 0
    bins = np.floor(H[pos] / width).astype(int)
    for b in np.unique(bins):
        m = bins == b
        if m.sum() >= min_count:
            xs.append(H[pos][m].mean())
            ys.append(y[pos][m].mean())
    # More uncertainty shouldn't make the game shorter: enforce non-decreasing.
    return CostCurve(xs, np.maximum.accumulate(ys))


def main(priors=PRIORS, seed=0):
    M = get_matrix()
    real, off_list = eval_sets()
    held_out = real[1::2]
    for prior in priors:
        print(f"\n== {prior}  (seed {seed})")
        f = None
        for rnd in range(ROUNDS):
            t = time.time()
            s = Solver(prior, M=M, f=f, seed=seed)
            trace = []
            r_real = {a: s.play(a, trace=trace if a % 2 == 0 else None) for a in real}
            r_off = [s.play(a) for a in off_list]
            held = [r_real[a] for a in held_out]
            label = "greedy H" if f is None else f"f round {rnd}"
            print(f"  {label:10} opener {WORDS[s.next_guess()].upper()}  ({time.time() - t:.0f}s)")
            print(f"    real     {summarise(list(r_real.values()))}")
            print(f"    held-out {summarise(held)}")
            print(f"    off-list {summarise(r_off)}   [VROOM: {r_off[0]}]")
            f = fit_cost_curve(trace)
        sample = [0, 0.5, 1, 2, 3, 4, 6, 8, 10]
        print("    f(H):  " + "  ".join(f"{h}:{float(f(np.array(h))):.2f}" for h in sample))
        out = HERE / "curves" / f"cost_{prior}_s{seed}.json"
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps(f.to_json()))
        print(f"    curve saved to {out.name}")


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--prior", choices=PRIORS, action="append", help="repeatable; default all")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    main(args.prior or PRIORS, args.seed)
