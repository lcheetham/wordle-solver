"""The four stages on the page, measured with the careful player (trap rule on).

  1 Beginner's   RAISE, CLOTH, trap rule
  2 2-look       10 grouped rules that look at only some tiles
  3 full         the best second word for every colour result (exceptions to stage 2)
  4 third word   a third word wherever 3 or more common words are still possible
Done twice: normal words only, and any allowed word. Writes cache/sheet_stages.json.
"""
import json
import time
from collections import defaultdict
from multiprocessing import Pool

import numpy as np

import sheet_careful as human
import sheet_curve as sc
from play import load_curve
from sheet_groups import make_groups
from solver import N_ANSWERS, WORDS, LookaheadSolver, expected_costs
from wordle import ALL_GREEN, HERE, decode, encode

N_GROUPS = 10


class NormalSolver(LookaheadSolver):
    """Same search, but it only ever guesses words from the original answer list."""

    def choose(self, cand, wc, turn):
        score = expected_costs(self.M[:N_ANSWERS], cand, wc, self.f)
        if len(cand) > self.threshold:
            return int(score.argmin())
        self._guess_pool = np.union1d(np.argsort(score, kind="stable")[:self.pool], cand[cand < N_ANSWERS])
        self._M_pool = self.M[self._guess_pool]
        return self._search(cand, turn)[1]

    def _shortlist(self, cand, w):
        picks = super()._shortlist(cand, w)
        return [g for g in picks if g < N_ANSWERS]


_solvers = {}


def start():
    sc._start()
    _solvers["odd"] = sc._s
    _solvers["normal"] = NormalSolver("soft", M=sc._s.M, f=load_curve("soft"))


def third(job):
    """Position after two words: finish it with and without the solver's third word."""
    name, o, p, g, p2, answers = job
    word = _solvers[name].next_guess(((o, p), (g, p2)))
    res = []
    for words in ([o, g], [o, g, word]):
        rng, cache = np.random.default_rng([p, g, p2, len(words)]), {}
        T = np.array([[human.play(sc._M, rng, words, a, 3, cache) for _ in range(human.REPEATS)] for a in answers])
        res.append((T.sum(0), (T > 6).sum(0)))
    return job, word, res


def main():
    t0 = time.time()
    S = json.loads((HERE / "cache" / "sheets.json").read_text())
    ix = {w: i for i, w in enumerate(WORDS)}
    o, cloth = ix["raise"], ix["cloth"]
    pats = sorted(S["counts"], key=lambda p: -S["counts"][p])
    codes, n = [encode(p) for p in pats], [S["counts"][p] for p in pats]
    out = {}
    with Pool(6, initializer=start) as pool:
        raw = dict(pool.imap_unordered(sc._cost, [(o, c) for c in codes]))
        C_all = np.array(n)[:, None] * np.stack([raw[c] for c in codes])
        M = np.load(HERE / "cache" / "patterns.npy", mmap_mode="r")
        plans, thirds = {}, []
        for name in ("normal", "odd"):
            C = C_all[:, :N_ANSWERS] if name == "normal" else C_all
            groups, steps = make_groups(C, pats, n, cloth, N_GROUPS)
            base = steps[-1]
            best = (C.argmin(1) if name == "normal" else
                    np.array([ix[S["sheets"]["absolute"][p]] for p in pats]))
            gain = np.array([C[i, base[i]] - C[i, best[i]] for i in range(len(pats))])
            order = [int(i) for i in np.argsort(-gain) if gain[i] > 1e-9]
            plans[name] = (groups, base, best, order)
            for i, c in enumerate(codes):
                g = int(best[i]) if i in order else base[i]
                a = np.flatnonzero(M[o, :N_ANSWERS] == c)
                by2 = defaultdict(list)
                for x in a:
                    by2[int(M[g, x])].append(int(x))
                thirds += [(name, o, c, g, p2, tuple(v)) for p2, v in by2.items() if p2 != ALL_GREEN and len(v) >= 3]
        jobs = {(o, c, int(w)) for _, base, best, order in plans.values()
                for i, c in enumerate(codes) for w in (cloth, base[i], best[i])}
        played = pool.imap_unordered(sc._human, sorted(jobs, key=lambda j: -n[codes.index(j[1])]))
        third_res = pool.imap_unordered(third, sorted(thirds, key=lambda j: -len(j[5])))
        played, third_res = dict(played), list(third_res)

    def stat(turns, lost):
        t, l = (turns + 1) / N_ANSWERS, lost / N_ANSWERS
        return {"mean": float(t.mean()), "se": float(t.std() / len(t) ** .5), "lost": float(l.mean()),
                "lost_se": float(l.std() / len(l) ** .5)}

    def total(plan):
        return [sum(played[c, int(w)][j] for c, w in zip(codes, plan)) for j in (0, 1)]

    for name, (groups, base, best, order) in plans.items():
        curve, plan = [], list(base)
        for i in [None] + order:
            if i is not None:
                plan[i] = int(best[i])
            curve.append(stat(*total(plan)))
        mine = [(job, w, r) for job, w, r in third_res if job[0] == name]
        # Counted position by position, not by subtracting two noisy totals. Won on guess 2:
        # 2 turns. One word left: 3. Two left: 3 and 4. Three or more: simulated.
        left = {}
        for c, g in zip(codes, plan):
            a = np.flatnonzero(M[o, :N_ANSWERS] == c)
            for p2, k in zip(*np.unique(M[g, a], return_counts=True)):
                left[c, int(g), int(p2)] = int(k)
        exact = sum(2 * k if p2 == ALL_GREEN else {1: 3, 2: 7}.get(k, 0) for (_, _, p2), k in left.items())
        helps = lambda r: (r[0][0] - r[1][0]).mean() > 0 or (r[0][1] - r[1][1]).mean() > 0
        t4 = [base4 + sum(r[1 if helps(r) else 0][j] for _, _, r in mine) for j, base4 in enumerate((exact, 0))]
        mine = [x for x in mine if helps(x[2])]
        mine.sort(key=lambda x: -float((x[2][0][0] - x[2][1][0]).mean()))
        stats = [stat(*total([cloth] * len(pats))), curve[0], curve[-1], stat(*t4)]
        covered = np.any([r["set"] for r in groups], axis=0)
        out[name] = {
            "groups": [[r["mask"], r["word"], [pats[i] for i in np.flatnonzero(r["set"])], r["answers"]] for r in groups],
            "covered": int(sum(k for k, x in zip(n, covered) if x)),
            "singles": [[pats[i], WORDS[int(best[i])]] for i in order],
            "curve3": [s["mean"] for s in curve],
            "thirds": [[decode(j[2]), WORDS[j[3]], decode(j[4]), WORDS[w], len(j[5]),
                        float((r[0][0] - r[1][0]).mean()), float((r[0][1] - r[1][1]).mean())] for j, w, r in mine],
            "left": {decode(c) + decode(p2): k for (c, _, p2), k in left.items() if p2 != ALL_GREEN},
            "second": {pats[i]: WORDS[int(w)] for i, w in enumerate(plan)},
            "stats": stats}
        print(f"\n{name}: {len(groups)} groups covering {out[name]['covered']}, {len(order)} singles, {len(mine)} third words, "
              f"{sum(ix[t[3]] >= N_ANSWERS for t in out[name]['thirds'])} of them odd")
        for i, s in enumerate(stats, 1):
            print(f"  stage {i}: {s['mean']:.3f} (+-{s['se']:.3f})  lost {100 * s['lost']:.3f}% (+-{100 * s['lost_se']:.3f}) = 1 in {1 / max(s['lost'], 1e-9):.0f}")
        print("  stage 3 after k singles:", {k: round(curve[k]["mean"], 3) for k in (10, 20, 30, 40, 50, 75) if k < len(curve)})
        g3 = [t[5] for t in out[name]["thirds"]]
        print("  third words: saving after k", {k: round(sum(g3[:k]) / N_ANSWERS, 4) for k in (20, 50, 100, 150, len(g3))},
              "not helping:", sum(x <= 0 for x in g3))
        for r in groups:
            print("   ", r["mask"], r["word"].upper(), r["cases"], r["answers"])
    (HERE / "cache" / "sheet_stages.json").write_text(json.dumps(out, indent=1))
    print(f"({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
