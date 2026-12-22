"""Can one second word safely cover several colour results, the way OLL ignores permutation?

  single   one colour result -> one word, CLOTH otherwise (sheet_curve.py)
  groups   a rule looks at only some tiles ("E yellow, R grey, ignore the rest");
           if two rules match, the more specific one wins. Each new rule must sit
           inside, around or apart from every earlier rule, so nothing is relearned.
  shared   only k different words, but every colour result separately told which
           to use. Fewest words, no saving in what has to be recognised.
All use normal words and are finished by the careful player, trap rule on.
"""
import json
import time
from itertools import product
from multiprocessing import Pool

import numpy as np

import sheet_curve as sc
from solver import N_ANSWERS, WORDS
from wordle import HERE, encode

KS = [5, 10, 15, 20, 30, 40, 60]
MATCH = {"-": "BYG", "B": "B", "Y": "Y", "G": "G", "+": "YG"}       # + is "in the word, either colour"


def make_groups(C, pats, counts, default, k):
    """k grouped rules, biggest estimated saving first, and the second word per case after each.

    C[case, word] is the summed expected cost over the answers in that case.
    """
    # distinct sets of cases, each described with as few tiles as possible
    P, sets = len(pats), {}
    for m in sorted(product("-+BYG", repeat=5), key=lambda m: (5 - m.count("-"), sum(x != "+" for x in m))):
        s = tuple(all(c in MATCH[x] for c, x in zip(p, m)) for p in pats)
        if any(s) and s not in sets:
            sets[s] = "".join(m)
    A, names, C32 = np.array(list(sets)), list(sets.values()), C.astype(np.float32)
    now, size = np.full(P, default), np.full(P, P + 1)      # size: of the rule deciding each case
    rules, steps = [], []
    while len(rules) < k:
        ok = np.ones(len(A), dtype=bool)
        for r in rules:
            both = (A & r["set"]).sum(1)
            ok &= (both == 0) | (both == r["set"].sum()) | (both == A.sum(1))
            ok &= ~(A == r["set"]).all(1)
        eff = A & (A.sum(1)[:, None] < size)
        gain = (eff * C[np.arange(P), now]).sum(1) - (eff.astype(np.float32) @ C32).min(1)
        i = int(np.argmax(np.where(ok, gain, -1)))
        e, w = eff[i], int(np.argmin(C[eff[i]].sum(0)))
        rules.append({"mask": names[i], "word": WORDS[w], "set": A[i], "cases": int(e.sum()), "gain": float(gain[i]),
                      "answers": sum(n for n, x in zip(counts, e) if x)})
        now[e], size[e] = w, A[i].sum()
        steps.append(now.tolist())
    return rules, steps


def main():
    t0 = time.time()
    S = json.loads((HERE / "cache" / "sheets.json").read_text())
    D = json.loads((HERE / "cache" / "sheet_curve.json").read_text())
    ix = {w: i for i, w in enumerate(WORDS)}
    opener, cloth = ix["raise"], ix["cloth"]
    pats = sorted(S["counts"], key=lambda p: -S["counts"][p])
    codes, P = [encode(p) for p in pats], len(pats)
    with Pool(5, initializer=sc._start) as pool:
        raw = dict(pool.imap_unordered(sc._cost, [(opener, c) for c in codes]))
        C = np.stack([S["counts"][p] * raw[c][:N_ANSWERS] for p, c in zip(pats, codes)])     # case x word

        plans = {"single": {}, "groups": {}, "shared": {}}
        single = {p: ix[w] for _, p, w, _ in D["variants"]["exact only, common"]["rules"]}
        order = [r[1] for r in D["variants"]["exact only, common"]["rules"]]
        for k in KS:
            known = set(order[:k])
            plans["single"][k] = [single[p] if p in known else cloth for p in pats]

        rules, steps = make_groups(C, pats, [S["counts"][p] for p in pats], cloth, max(KS))
        plans["groups"] = {k: steps[k - 1] for k in KS}

        chosen, best = [cloth], C[:, cloth].copy()
        while len(chosen) <= max(KS):
            w = int(np.argmin(np.minimum(C, best[:, None]).sum(0)))
            chosen.append(w)
            best = np.minimum(best, C[:, w])
            if len(chosen) - 1 in KS:
                plans["shared"][len(chosen) - 1] = [chosen[j] for j in C[:, chosen].argmin(1)]

        jobs = {(opener, c, w) for v in plans.values() for plan in v.values() for c, w in zip(codes, plan)}
        played = dict(pool.imap_unordered(sc._human, sorted(jobs, key=lambda j: -S["counts"][pats[codes.index(j[1])]])))
    print(f"{'rules':>5}  " + "  ".join(f"{n:>22}" for n in plans))
    for k in KS:
        cells = []
        for v in plans.values():
            t = (sum(played[c, w][0] for c, w in zip(codes, v[k])) + 1) / N_ANSWERS
            lost = sum(played[c, w][1] for c, w in zip(codes, v[k])).mean() / N_ANSWERS
            cells.append(f"{t.mean():.3f}, lost 1 in {1 / lost:3.0f}")
        print(f"{k:5}  " + "  ".join(f"{c:>22}" for c in cells))
    print("\nfirst 20 group rules (- ignore, + in the word):")
    for r in rules[:20]:
        print(f"  {r['mask']} {r['word'].upper()}  covers {r['cases']:3} results, {r['answers']:4} answers, gain {r['gain']:.1f}")
    covered = np.any([r["set"] for r in rules[:20]], axis=0)
    print("answers with a rule at 20:", sum(S["counts"][p] for p, x in zip(pats, covered) if x))
    print(f"({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
