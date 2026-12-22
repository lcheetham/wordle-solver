"""Accuracy against number of rules memorised, one rule at a time.

Two kinds of rule, both naming a second word after the fixed opener:
  letters  "R and E turned up, any colour"      covers several colour results
  exact    "R grey, A yellow, ..."              covers one, and beats a letter rule
Rules are added greedily by estimated saving, so any two cut-offs nest: the
bigger set never changes a rule from the smaller one, only adds exceptions.
Games are finished by the careful player from sheet_careful.py, trap rule on.
"""
import json
import time
from multiprocessing import Pool

import numpy as np

import sheet_careful as human
from matrix import get_matrix
from play import load_curve
from sheet_levels import letters_found
from solver import N_ANSWERS, WORDS, LookaheadSolver, expected_costs
from wordle import ALL_GREEN, HERE, decode, encode

SHOW = [0, 5, 10, 15, 20, 30, 40, 50, 75, 100, 131]
_s = _M = None


def _start():
    global _s, _M
    _s = LookaheadSolver("soft", f=load_curve("soft"))
    _M = np.ascontiguousarray(_s.M[:, :N_ANSWERS])


def _cost(job):
    opener, p = job
    cand = _s.candidates(((opener, p),))
    return p, expected_costs(_s.M, cand, _s.w[cand], _s.f)


def _human(job):
    """(turns summed, games lost) per repeat for every answer in case p with second word g."""
    opener, p, g = job
    rng, cache = np.random.default_rng([p, g]), {}
    T = np.array([[human.play(_M, rng, [opener, g], int(a), 3, cache) for _ in range(human.REPEATS)]
                  for a in np.flatnonzero(_M[opener] == p)])
    return (p, g), (T.sum(axis=0), (T > 6).sum(axis=0))


def add_rules(counts, costs, default, groups, letter_word, exact_word, use_letters):
    """Greedy order: [(kind, key, word, est saving)], stopping when nothing helps."""
    now, exact, out = {p: default for p in counts}, set(), []
    moves = [("exact", p) for p in counts] + ([("letters", k) for k in groups] if use_letters else [])
    while moves:
        def gain(m):
            kind, k = m
            if kind == "exact":
                return counts[k] * (costs[k][now[k]] - costs[k][exact_word[k]])
            return sum(counts[p] * (costs[p][now[p]] - costs[p][letter_word[k]]) for p in groups[k] if p not in exact)
        best = max(moves, key=gain)
        g = gain(best)
        if g <= 1e-9:
            break
        kind, k = best
        w = exact_word[k] if kind == "exact" else letter_word[k]
        for p in ([k] if kind == "exact" else [p for p in groups[k] if p not in exact]):
            now[p] = w
        if kind == "exact":
            exact.add(k)
        moves.remove(best)
        out.append((kind, k, w, float(g)))
    return out


def apply(rules, counts, default, groups):
    letters = {k: w for kind, k, w, _ in rules if kind == "letters"}
    exact = {k: w for kind, k, w, _ in rules if kind == "exact"}
    group_of = {p: k for k, ps in groups.items() for p in ps}
    return {p: exact.get(p, letters.get(group_of[p], default)) for p in counts}


def main():
    t0 = time.time()
    M, ix = get_matrix(), {w: i for i, w in enumerate(WORDS)}
    S = json.loads((HERE / "cache" / "sheets.json").read_text())
    opener = ix[S["opener"]]
    counts = {encode(p): n for p, n in S["counts"].items()}
    solver_word = {encode(p): ix[w] for p, w in S["sheets"]["absolute"].items()}
    by_size = sorted(counts, key=lambda p: -counts[p])
    with Pool(5, initializer=_start) as pool:
        costs = dict(pool.imap_unordered(_cost, [(opener, p) for p in by_size]))
        default = int(np.argmin(sum(counts[p] * costs[p][:N_ANSWERS] for p in counts)))
        groups = {}
        for p in counts:
            groups.setdefault(letters_found(p, S["opener"]), []).append(p)
        letter_word = {k: int(np.argmin(sum(counts[p] * costs[p][:N_ANSWERS] for p in ps))) for k, ps in groups.items()}
        common_word = {p: int(np.argmin(costs[p][:N_ANSWERS])) for p in counts}
        variants = {}
        for wname, ew in (("common", common_word), ("solver", solver_word)):
            for lname, ul in (("exact only", False), ("letters+exact", True)):
                variants[f"{lname}, {wname}"] = add_rules(counts, costs, default, groups, letter_word, ew, ul)
        jobs = {(opener, p, w) for p in counts for w in (default, letter_word[letters_found(p, S["opener"])],
                                                          common_word[p], solver_word[p])}
        played = dict(pool.imap_unordered(_human, sorted(jobs, key=lambda j: -counts[j[1]])))
    out = {}
    for name, rules in variants.items():
        print(f"\n{name}: {len(rules)} rules")
        curve = []
        for k in range(len(rules) + 1):
            sheet = apply(rules[:k], counts, default, groups)
            turns = sum(played[p, w][0] for p, w in sheet.items()) + 1      # +1: the opener itself
            lost = sum(played[p, w][1] for p, w in sheet.items())
            mean, loss = turns / N_ANSWERS, lost / N_ANSWERS
            curve.append([float(mean.mean()), float(loss.mean())])
            if k in SHOW or k == len(rules):
                se = human.REPEATS ** 0.5
                kinds = sum(r[0] == "letters" for r in rules[:k])
                print(f"  {k:3} ({kinds:2} letter)  mean {mean.mean():.3f} (+-{mean.std() / se:.3f})  "
                      f"lost 1 in {1 / loss.mean():.0f} ({100 * loss.mean():.2f}% +-{100 * loss.std() / se:.2f})")
        out[name] = {"curve": curve, "rules": [[kind, k if kind == "letters" else decode(k), WORDS[w], g]
                                               for kind, k, w, g in rules]}
    (HERE / "cache" / "sheet_curve.json").write_text(json.dumps(
        {"opener": S["opener"], "default": WORDS[default], "variants": out}, indent=1))
    print(f"({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
