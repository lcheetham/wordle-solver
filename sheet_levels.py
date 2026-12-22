"""Second-guess rules in levels, each level only adding to the one before.

A rule looks at WHICH letters of the opener turned up (green or yellow alike)
and names a second word; anything without a rule plays the default word.
Each rule's saving over the default is independent of the other rules, so
sorting by saving gives levels that nest: moving up never changes a rule.
Second words come from the original answer list, so they are normal words.
"""
import argparse
import json
import os
import time
from multiprocessing import Pool

import numpy as np

from matrix import get_matrix
from play import load_curve
from sheet import play_with_sheet
from simulate import summarise
from solver import N_ANSWERS, WORDS, LookaheadSolver, expected_costs
from wordle import ALL_GREEN, HERE, decode


def ranked_rules(cases_by_key, counts, costs, default, pool):
    """[(saving per game, key, word)], biggest saving first."""
    total = N_ANSWERS
    rules = []
    for key, cases in cases_by_key.items():
        est = sum(counts[p] * costs[p][:pool] for p in cases)
        g = int(np.argmin(est))
        saving = float(est[default] - est[g]) / total
        if g != default and saving > 1e-9:
            rules.append((saving, key, g))
    return sorted(rules, key=lambda r: -r[0])


def letters_found(p, opener_word):
    return "".join(c.upper() for c, colour in zip(opener_word, decode(p)) if colour != "B")


def sheet_for(rules, cases_by_key, counts, default):
    sheet = {p: default for p in counts}
    for _, key, g in rules:
        for p in cases_by_key[key]:
            sheet[p] = g
    return sheet


_solver = None


def _start_worker():
    global _solver
    _solver = LookaheadSolver("soft", f=load_curve("soft"))


def _case_cost(job):
    opener, p = job
    cand = _solver.candidates(((opener, p),))
    return p, expected_costs(_solver.M, cand, _solver.w[cand], _solver.f)[:N_ANSWERS]


def _play_case(job):
    """Turns taken for every real answer in colour case p when `word` is guess 2."""
    opener, p, word = job
    answers = np.flatnonzero(_solver.M[opener, :N_ANSWERS] == p)
    return (p, word), [play_with_sheet(_solver, opener, {p: word}, int(a)) for a in answers]


def main(levels, workers):
    t0 = time.time()
    M = get_matrix()
    # The opener comes from the solver itself, same as play.py.
    opener = LookaheadSolver("soft", M=M, f=load_curve("soft")).next_guess(())
    pats, n = np.unique(M[opener, :N_ANSWERS], return_counts=True)
    counts = {int(p): int(c) for p, c in zip(pats, n) if p != ALL_GREEN}
    biggest_first = sorted(counts, key=counts.get, reverse=True)

    with Pool(workers, initializer=_start_worker) as pool:
        costs = dict(pool.imap_unordered(_case_cost, [(opener, p) for p in biggest_first]))
        default = int(np.argmin(sum(counts[p] * costs[p] for p in counts)))
        by_letters = {}
        for p in counts:
            by_letters.setdefault(letters_found(p, WORDS[opener]), []).append(p)
        rules = ranked_rules(by_letters, counts, costs, default, N_ANSWERS)

        # A case's games depend only on its own second word, so play each
        # (case, word) once and assemble every level from those results.
        jobs = {(opener, p, default) for p in counts}
        jobs |= {(opener, p, g) for _, key, g in rules for p in by_letters[key]}
        jobs = sorted(jobs, key=lambda j: -counts[j[1]])
        played = dict(pool.imap_unordered(_play_case, jobs))

    def turns(k):
        sheet = sheet_for(rules[:k], by_letters, counts, default)
        return [1] + [t for p, g in sheet.items() for t in played[p, g]]   # [1]: the opener itself

    print(f"opener {WORDS[opener].upper()}, default {WORDS[default].upper()}, {len(rules)} rules")
    out_rules = []
    for saving, key, g in rules:
        cases = by_letters[key]
        real = sum(sum(played[p, default]) - sum(played[p, g]) for p in cases)
        out_rules.append({"letters": key, "word": WORDS[g], "answers": sum(counts[p] for p in cases),
                          "est_saving": saving, "guesses_saved": real})
        print(f"  {key or 'nothing':7} {WORDS[g].upper()}  {out_rules[-1]['answers']:4} answers  "
              f"est {saving * N_ANSWERS:5.1f}  measured {real:4} guesses saved over all answers")
    out_levels = []
    for k in levels:
        k = min(k, len(rules))
        res = turns(k)
        assert len(res) == N_ANSWERS
        words = len({default} | {g for _, _, g in rules[:k]})
        print(f"{k:3} rules, {words:2} words  {summarise(res)}")
        out_levels.append({"rules": k, "words": words, "mean": sum(res) / len(res),
                           "within4": sum(r <= 4 for r in res) / len(res), "over6": sum(r > 6 for r in res)})
    (HERE / "cache" / "sheet_levels.json").write_text(json.dumps({
        "opener": WORDS[opener], "default": WORDS[default], "levels": out_levels, "rules": out_rules}, indent=1))
    print(f"({time.time() - t0:.0f}s, {workers} workers)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("levels", type=int, nargs="*", default=[0, 5, 12, 31], help="rule counts to report")
    ap.add_argument("--workers", type=int, default=max(1, min(6, (os.cpu_count() or 2) - 2)))
    a = ap.parse_args()
    main(a.levels, a.workers)
