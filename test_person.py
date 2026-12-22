"""The exact scores in person.py against a plain simulation that shares none of its code."""
import json
import random
from multiprocessing import Pool

import numpy as np

from person import Person
from sheet_stages import SPLIT
from solver import N_ANSWERS, WORDS
from wordle import HERE, feedback

COMMON = WORDS[:N_ANSWERS]
FB = {}


def fb(g, a):
    if (g, a) not in FB:
        FB[g, a] = feedback(g, a)
    return FB[g, a]


def finish(answer, plan, rng, splits):
    """Turns taken. `plan` maps the colours seen so far to the word the sheet says to play."""
    left, seen, turn = COMMON, (), 0
    while True:
        turn += 1
        guess = plan(seen)
        if guess is None:
            same = [i for i in range(5) if len({w[i] for w in left}) == 1]
            if turn < 6 and len(left) >= SPLIT.get(len(same), 10 ** 9):
                key = tuple(left)
                if key not in splits:
                    differ = {w[i] for w in left for i in range(5) if i not in same}
                    hits = {w: len(differ & set(w)) for w in COMMON}
                    top = max(hits.values())
                    splits[key] = [w for w in COMMON if hits[w] == top and len({fb(w, x) for x in left}) > 1] if top > 1 else []
                if splits[key]:
                    guess = rng.choice(splits[key])
        guess = guess or rng.choice(left)
        p = fb(guess, answer)
        if p == "GGGGG":
            return turn
        seen += (p,)
        left = [w for w in left if fb(guess, w) == p]


def plan_for(d, level, opener):
    thirds = {(p, q): w for p, _, q, w, *_ in d["thirds"]}
    groups = sorted(d["groups"], key=lambda g: len(g[2]))

    def plan(seen):
        if not seen:
            return opener
        if len(seen) == 1:
            if level == 1:
                return d["default"]
            if level == 2:
                return next((g[1] for g in groups if seen[0] in g[2]), d["default"])
            return d["second"][seen[0]]
        return thirds.get(seen) if level == 4 and len(seen) == 2 else None
    return plan


def play_all(job):
    d, level, opener, answers, repeats = job
    rng, splits, turns = random.Random(level), {}, []
    for a in answers:
        turns += [finish(a, plan_for(d, level, opener), rng, splits) for _ in range(repeats)]
    return level, turns


def test_small_position():
    """COVER-style endings: exact value against 20,000 random games."""
    words = [w for w in COMMON if w[1] == "o" and w.endswith("er")]
    P, cand = Person(SPLIT), np.array([WORDS.index(w) for w in words])
    exact = P.value(cand, 3) / len(cand)
    rng, splits, got = random.Random(1), {}, []
    for i in range(20000):
        a = words[i % len(words)]
        # start from this position: two "played" words that told us exactly this much
        left, turn = words, 2
        while True:
            turn += 1
            same = [k for k in range(5) if len({w[k] for w in left}) == 1]
            g = None
            if turn < 6 and len(left) >= SPLIT.get(len(same), 10 ** 9):
                key = tuple(left)
                if key not in splits:
                    differ = {w[k] for w in left for k in range(5) if k not in same}
                    hits = {w: len(differ & set(w)) for w in COMMON}
                    top = max(hits.values())
                    splits[key] = [w for w in COMMON if hits[w] == top and len({fb(w, x) for x in left}) > 1] if top > 1 else []
                g = rng.choice(splits[key]) if splits[key] else None
            g = g or rng.choice(left)
            if g == a:
                break
            left = [w for w in left if fb(g, w) == fb(g, a)]
        got.append(turn)
    assert abs(np.mean(got) - exact[0]) < 4 * np.std(got) / len(got) ** .5, (np.mean(got), exact)


def test_sheet(repeats=40):
    path = HERE / "cache" / "sheet_stages.json"
    if not path.exists():
        return print("    (skipped: run sheet_stages.py first)")
    D = json.loads(path.read_text())
    for name in ("normal", "odd"):
        jobs = [(D[name], lv, D["opener"], COMMON[k::6], repeats) for lv in (1, 2, 3, 4) for k in range(6)]
        turns = {lv: [] for lv in (1, 2, 3, 4)}
        with Pool(6) as pool:
            for lv, t in pool.imap_unordered(play_all, jobs):
                turns[lv] += t
        for lv, t in turns.items():
            s, t = D[name]["stats"][lv - 1], np.array(t)
            lost = (t > 6).sum()
            print(f"    {name} level {lv}: exact {s['mean']:.4f}, simulated {t.mean():.4f}; "
                  f"lost exact {s['lost'] * len(t):.1f}, simulated {lost} of {len(t)}; longest {t.max()}")
            assert abs(t.mean() - s["mean"]) < 4 * t.std() / len(t) ** .5
            expect = s["lost"] * len(t)
            assert abs(lost - expect) <= 5 * max(expect, 0) ** .5 + (0 if expect == 0 else 1)


if __name__ == "__main__":
    for t in (test_small_position, test_sheet):
        t()
        print("ok ", t.__name__)
