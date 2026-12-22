"""How do the levels hold up without the solver finishing the game?

After the sheet's second word, a "careful player" picks at random among the
original answer words that still fit every colour seen. Optionally they also
know the trap rule: when 3 or more words fit and they all agree in at least
`shared` positions (_IGHT and friends), don't guess one of them; play the
common word containing the most of the letters that differ.
Repeated many times per answer to average out the luck.
"""
import json
from multiprocessing import Pool

import numpy as np

from matrix import get_matrix, to_codes
from sheet_levels import letters_found
from solver import N_ANSWERS, WORDS
from wordle import ALL_GREEN, HERE, decode, encode

REPEATS = 100
CODES = to_codes(WORDS[:N_ANSWERS])
HAS = np.stack([(CODES == c).any(axis=1) for c in range(26)], axis=1).astype(int)   # word x letter


def trap_word(cand, shared, cache):
    """Splitting word if `cand` is a trap, else None."""
    key = cand.tobytes()
    if key not in cache:
        C = CODES[cand]
        differs = (C != C[0]).any(axis=0)
        cache[key] = None
        if 5 - differs.sum() >= shared:
            letters = np.unique(C[:, differs])
            hits = HAS[:, letters].sum(axis=1)
            if hits.max() >= 2:
                cache[key] = int(np.argmax(hits))
    return cache[key]


def play(M, rng, first_two, answer, shared, cache):
    cand = np.arange(N_ANSWERS)
    for turn in range(1, 30):
        if turn <= len(first_two):
            g = first_two[turn - 1]
        else:
            g = None
            if shared and turn < 6 and len(cand) >= 3:      # on guess 6 you have to go for it
                g = trap_word(cand, shared, cache)
            if g is None or (M[g, cand] == M[g, cand[0]]).all():
                g = int(rng.choice(cand))
        p = M[g, answer]
        if p == ALL_GREEN:
            return turn
        cand = cand[M[g, cand] == p]


def run(job):
    level, shared = job
    M = np.ascontiguousarray(get_matrix()[:, :N_ANSWERS])
    d = json.loads((HERE / "cache" / "sheet_levels.json").read_text())
    idx = {w: i for i, w in enumerate(WORDS)}
    opener, default = idx[d["opener"]], idx[d["default"]]
    if level == "absolute":
        sheet = json.loads((HERE / "cache" / "sheets.json").read_text())["sheets"]["absolute"]
        pick = {encode(k): idx[w] for k, w in sheet.items()}.get
    else:
        rules = {r["letters"]: idx[r["word"]] for r in d["rules"][:level or 0]}
        pick = lambda p: rules.get(letters_found(p, d["opener"]), default)
    rng, cache = np.random.default_rng(0), {}
    T = np.empty((REPEATS, N_ANSWERS), dtype=int)
    for a in range(N_ANSWERS):
        p = int(M[opener, a])
        two = [opener] + ([pick(p)] if level is not None and p != ALL_GREEN else [])
        for r in range(REPEATS):
            T[r, a] = play(M, rng, two, a, shared, cache)
    lost = (T > 6).mean(axis=1)
    return job, T.mean(), T.mean(axis=1).std() / REPEATS ** 0.5, lost.mean(), lost.std() / REPEATS ** 0.5


if __name__ == "__main__":
    jobs = [(lv, sh) for lv in (None, 0, 5, 12, 31, "absolute") for sh in (0, 4, 3)]
    out = []
    with Pool(5) as pool:
        for (lv, sh), mean, se, lost, lse in pool.imap(run, jobs):
            name = "RAISE only" if lv is None else lv if lv == "absolute" else f"{lv} rules"
            trap = f"trap rule, {sh}+ shared" if sh else "no trap rule"
            print(f"{name:11} {trap:22} mean {mean:.3f} (+-{se:.3f})  lost {100 * lost:.2f}% (+-{100 * lse:.2f})", flush=True)
            out.append({"level": lv, "shared": sh, "mean": mean, "lost": lost})
    (HERE / "cache" / "sheet_careful.json").write_text(json.dumps(out, indent=1))
