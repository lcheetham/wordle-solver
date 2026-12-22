"""Choose and score every word on the cheat sheet.

  1 Beginner's   the opener, then the same second word every time
  2 2-look       10 grouped rules that look at only some of the tiles
  3 exact        the best second word for every colour result
  4 third word   a third word where 3 or more common words are still possible

A word is judged by who has to finish the game. Here that's a person, so each one is
scored by how the simulated person in person.py does after it: average guesses, plus
10 for a loss. The solver's own estimate is only used to draw up the shortlists.
Done twice: normal words only, and any accepted word. Writes cache/sheet_stages.json.

  python sheet_stages.py            opens with OPENER below
  python sheet_stages.py crane      opens with CRANE
"""
import json
import sys
import time
from itertools import product
from multiprocessing import Pool

import numpy as np

from matrix import get_matrix
from person import Person, score
from play import load_curve
from solver import N_ANSWERS, WORDS, expected_costs, make_prior
from wordle import ALL_GREEN, HERE, decode

SPLIT = {2: 6, 3: 3, 4: 3}      # split when 6+ words share 2 places, or 3+ share 3
N_GROUPS = 10
MATCH = {"-": "BYG", "B": "B", "Y": "Y", "G": "G", "+": "YG"}       # + is "in the word, either colour"
IX = {w: i for i, w in enumerate(WORDS)}
OPENER = "crane"


def start(opener):
    global M, W, F, ME, O
    O = IX[opener]
    M, W, F = get_matrix(), make_prior("soft"), load_curve("soft")
    ME = Person(SPLIT, M)


def fits(history):
    c = np.arange(len(WORDS))
    for g, p in history:
        c = c[M[g, c] == p]
    return c


def estimate(p):
    c = fits([(O, p)])
    return expected_costs(M, c, W[c], F)


def second(job):
    """Person's score after each word as guess 2, summed over the answers in case p."""
    p, words = job
    a = fits([(O, p)])
    a = a[a < N_ANSWERS]
    return p, words, np.array([ME.after(w, a, 2) for w in words])


def third(job):
    """One position after two words: the person alone, then the best third word from each set."""
    p, g, p2 = job
    c = fits([(O, p), (g, p2)])
    a = c[c < N_ANSWERS]
    est = expected_costs(M, c, W[c], F)
    alone, out = ME.value(a, 3), {}
    for name, n in (("normal", N_ANSWERS), ("odd", len(WORDS))):
        words = np.union1d(np.argsort(est[:n], kind="stable")[:80], a)
        v = np.array([ME.after(w, a, 3) for w in words])
        i = np.lexsort((words >= N_ANSWERS, np.round(score(v), 9)))[0]      # ties: the normal word
        out[name] = (int(words[i]), v[i])
    return job, len(a), alone, out


def masks(pats):
    """Distinct sets of colour results, each described with as few tiles as possible."""
    sets = {}
    for m in sorted(product("-+BYG", repeat=5), key=lambda m: (5 - m.count("-"), sum(x != "+" for x in m))):
        s = tuple(all(c in MATCH[x] for c, x in zip(p, m)) for p in pats)
        if any(s) and s not in sets:
            sets[s] = "".join(m)
    return np.array(list(sets)), list(sets.values())


def make_groups(C, A, names, default):
    """Grouped rules, biggest saving first. If two match, the more specific one wins, and
    each new rule sits inside, around or apart from the earlier ones, so none is relearned."""
    P = C.shape[0]
    now, size, rules = np.full(P, default), np.full(P, P + 1), []
    while len(rules) < N_GROUPS:
        ok = np.ones(len(A), dtype=bool)
        for r in rules:
            both = (A & r["set"]).sum(1)
            ok &= (both == 0) | (both == r["set"].sum()) | (both == A.sum(1))
            ok &= ~(A == r["set"]).all(1)
        eff = A & (A.sum(1)[:, None] < size)
        gain = (eff * C[np.arange(P), now]).sum(1) - (eff.astype(float) @ C).min(1)
        i = int(np.argmax(np.where(ok, gain, -1)))
        w = int(np.argmin(C[eff[i]].sum(0)))
        rules.append({"mask": names[i], "word": w, "set": A[i]})
        now[eff[i]], size[eff[i]] = w, A[i].sum()
    return rules, now


def main(opener=OPENER):
    t0 = time.time()
    start(opener)
    codes, n = np.unique(M[O, :N_ANSWERS], return_counts=True)
    keep = codes != ALL_GREEN
    codes, n = codes[keep][np.argsort(-n[keep], kind="stable")], np.sort(n[keep])[::-1]
    pats = [decode(int(c)) for c in codes]
    A, names = masks(pats)
    with Pool(6, initializer=start, initargs=(opener,)) as pool:
        E = n[:, None] * np.stack(pool.map(estimate, [int(c) for c in codes]))
        # Shortlists from the estimate: the best words for each case, for all cases
        # together, and for every set of cases a grouped rule could cover.
        short = [set() for _ in pats]
        for size in (N_ANSWERS, len(WORDS)):
            e = E[:, :size]
            overall = set(np.argsort(e.sum(0))[:25].tolist())
            top = np.argpartition(A.astype(np.float32) @ e.astype(np.float32), 3, axis=1)[:, :3]
            for i in range(len(pats)):
                short[i] |= overall | set(np.argsort(e[i])[:80].tolist()) | set(top[A[:, i]].ravel().tolist())
        jobs = []
        for i, c in enumerate(codes):
            ws = sorted(short[i])
            step = 40 if n[i] > 30 else 400
            jobs += [(n[i] * len(ws[k:k + step]), (int(c), ws[k:k + step])) for k in range(0, len(ws), step)]
        jobs = [j for _, j in sorted(jobs, key=lambda x: -x[0])]
        print(f"{sum(map(len, short))} second words to score ({time.time() - t0:.0f}s)", flush=True)
        row, T = {int(c): i for i, c in enumerate(codes)}, np.full((len(pats), len(WORDS), 2), 1e6)
        for p, ws, v in pool.imap_unordered(second, jobs):
            T[row[p], ws] = v
        C = score(T)
        print(f"second words scored ({time.time() - t0:.0f}s)", flush=True)

        default = int(C[:, :N_ANSWERS].sum(0).argmin())
        plans = {}
        for name, size in (("normal", N_ANSWERS), ("odd", len(WORDS))):
            groups, base = make_groups(C[:, :size], A, names, default)
            best = C[:, :size].argmin(1)
            gain = C[np.arange(len(pats)), base] - C[np.arange(len(pats)), best]
            order = [int(i) for i in np.argsort(-gain, kind="stable") if gain[i] > 1e-9]
            full = base.copy()
            full[order] = best[order]
            plans[name] = (groups, base, full, order)
        jobs = set()
        for _, _, full, _ in plans.values():
            for c, g in zip(codes, full):
                q, k = np.unique(M[g, :N_ANSWERS][M[O, :N_ANSWERS] == c], return_counts=True)
                jobs |= {(int(c), int(g), int(x)) for x, m in zip(q, k) if m >= 3 and x != ALL_GREEN}
        thirds = {j: r for j, *r in pool.imap_unordered(third, sorted(jobs), chunksize=4)}

    def stat(t):
        t = (np.asarray(t, float) + (1, 0)) / N_ANSWERS         # + the game the opener wins outright
        return {"mean": float(t[0]), "lost": float(t[1])}

    rows, out = np.arange(len(pats)), {}
    top = np.argsort(C[:, :N_ANSWERS].sum(0))[:5]
    print("same second word every time:", [(WORDS[w], round((float(C[:, w].sum()) + 1) / N_ANSWERS, 4)) for w in top])
    for name, (groups, base, full, order) in plans.items():
        curve, plan = [stat(T[rows, base].sum(0))], base.copy()
        for i in order:
            plan[i] = full[i]
            curve.append(stat(T[rows, plan].sum(0)))
        total, rules, left = np.zeros(2), [], {}
        for c, g in zip(codes, full):
            q, k = np.unique(M[g, :N_ANSWERS][M[O, :N_ANSWERS] == c], return_counts=True)
            for x, m in zip(q, k):
                if x == ALL_GREEN:
                    total += (2, 0)
                    continue
                left[decode(int(c)) + decode(int(x))] = int(m)
                if m < 3:
                    total += (3 * m + (m == 2), 0)          # one word left: guess 3. Two left: guess 3 or 4.
                else:
                    _, alone, options = thirds[int(c), int(g), int(x)]
                    w, v = options[name]
                    save = float(score(alone) - score(v))
                    total += v if save > 1e-9 else alone
                    if save > 1e-9:
                        rules.append([decode(int(c)), WORDS[g], decode(int(x)), WORDS[w], int(m), save])
        rules.sort(key=lambda r: -r[5])
        covered = np.any([r["set"] for r in groups], axis=0)
        out[name] = {
            "default": WORDS[default],
            "groups": [[r["mask"], WORDS[r["word"]], [p for p, x in zip(pats, r["set"]) if x]] for r in groups],
            "covered": int(n[covered].sum()),
            "singles": [[pats[i], WORDS[full[i]], float(C[i, base[i]] - C[i, full[i]])] for i in order],
            "curve3": curve,
            "thirds": rules,
            "left": left,
            "second": {p: WORDS[g] for p, g in zip(pats, full)},
            "stats": [stat(T[:, default].sum(0)), curve[0], curve[-1], stat(total)]}
        print(f"\n{name}: 10 groups covering {out[name]['covered']}, {len(order)} singles, {len(rules)} third words")
        for i, s in enumerate(out[name]["stats"], 1):
            print(f"  level {i}: {s['mean']:.4f}  lost " + (f"1 in {1 / s['lost']:.0f}" if s["lost"] else "none"))
        print("  groups", [(r["mask"], WORDS[r["word"]]) for r in groups])
        print("  singles saving under 0.1 / 0.5 guesses in 2,315 games:", sum(s[2] < .1 for s in out[name]["singles"]), sum(s[2] < .5 for s in out[name]["singles"]))
        print("  thirds  saving under 0.1 / 0.5:", sum(r[5] < .1 for r in rules), sum(r[5] < .5 for r in rules))
    out["seen"], out["opener"] = pats, opener
    (HERE / "cache" / "sheet_stages.json").write_text(json.dumps(out, indent=1))
    print(f"({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main(*[w.lower() for w in sys.argv[1:2]])
