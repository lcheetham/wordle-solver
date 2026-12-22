"""Second-guess cheat sheets: absolute (the solver's own picks) vs practical.

After the fixed opener, each colour result gets a second word. The practical
sheet allows any word within `tolerance` expected guesses of the best for that
case, then picks as few distinct words as possible so every case is covered
(greedy set cover: keep taking the word that covers the most uncovered cases).
Each sheet is then tested for real: play every answer with the second guess
forced from the sheet and the solver finishing the game (15+ minutes). Use
--quick to write cache/sheets.json without that test, which is all the page needs.
"""
import json
import sys
import time

import numpy as np

from play import load_curve
from simulate import eval_sets, summarise
from solver import N_ANSWERS, WORDS, LookaheadSolver, expected_costs
from wordle import ALL_GREEN, HERE, decode

TOLERANCES = [0.02, 0.05, 0.1, 0.2, 0.3]


def case_costs(s, opener):
    """Colour results after the opener that occur for real answers, how often,
    and the estimated cost of every possible second guess for each."""
    pats = s.M[opener, :N_ANSWERS]
    cases, counts = np.unique(pats[pats != ALL_GREEN], return_counts=True)
    costs = {}
    for p in cases:
        cand = s.candidates(((opener, int(p)),))
        costs[int(p)] = expected_costs(s.M, cand, s.w[cand], s.f)
    return dict(zip(map(int, cases), map(int, counts))), costs


def practical_sheet(s, opener, counts, costs, tolerance):
    own = {p: s.next_guess(((opener, p),)) for p in counts}
    acceptable = {}
    for p, c in costs.items():
        ok = set(np.flatnonzero(c <= c.min() + tolerance).tolist())
        ok.add(own[p])
        acceptable[p] = ok
    uncovered, chosen = set(counts), []
    while uncovered:
        cover = {}
        for p in uncovered:
            for g in acceptable[p]:
                cover.setdefault(g, []).append(p)
        # most cases covered; ties -> most games covered
        g = max(cover, key=lambda g: (len(cover[g]), sum(counts[p] for p in cover[g])))
        chosen.append(g)
        uncovered -= set(cover[g])
    chosen_set = set(chosen)
    sheet = {}
    for p in counts:
        options = acceptable[p] & chosen_set
        sheet[p] = own[p] if own[p] in options else min(options, key=lambda g: costs[p][g])
    return sheet


def play_with_sheet(s, opener, sheet, answer, max_turns=20):
    p1 = int(s.M[opener, answer])
    if p1 == ALL_GREEN:
        return 1
    history = [(opener, p1)]
    g2 = sheet.get(p1)
    if g2 is None:                      # case never seen with real answers: ask the solver
        g2 = s.next_guess(tuple(history))
    for turn in range(2, max_turns + 1):
        g = g2 if turn == 2 else s.next_guess(tuple(history))
        if g is None:
            return None
        p = int(s.M[g, answer])
        if p == ALL_GREEN:
            return turn
        history.append((g, p))
    return None


def main(quick):
    s = LookaheadSolver("soft", f=load_curve("soft"))
    opener = s.next_guess(())
    counts, costs = case_costs(s, opener)
    real, off_list = eval_sets()
    print(f"opener {WORDS[opener].upper()}, {len(counts)} colour results to cover", flush=True)

    sheets = {"absolute": {p: s.next_guess(((opener, p),)) for p in counts}}
    for t in TOLERANCES:
        sheets[f"tol {t}"] = practical_sheet(s, opener, counts, costs, t)

    out = HERE / "cache" / "sheets.json"
    out.write_text(json.dumps({
        "opener": WORDS[opener],
        "counts": {decode(p): n for p, n in counts.items()},
        "sheets": {k: {decode(p): WORDS[g] for p, g in v.items()} for k, v in sheets.items()},
    }, indent=1))
    if quick:
        return

    print(f"\n{'sheet':10} {'words':>5}   real answers / off-list", flush=True)
    for name, sheet in sheets.items():
        t0 = time.time()
        r_real = [play_with_sheet(s, opener, sheet, a) for a in real]
        r_off = [play_with_sheet(s, opener, sheet, a) for a in off_list]
        n_words = len(set(sheet.values()))
        print(f"{name:10} {n_words:5}   {summarise(r_real)}", flush=True)
        print(f"{'':16}   {summarise(r_off)}   ({time.time() - t0:.0f}s)", flush=True)


if __name__ == "__main__":
    main(quick="--quick" in sys.argv[1:])
