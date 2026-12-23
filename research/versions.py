"""The four versions of the realistic player: how much the main result depends on the mistakes people make.

For each one: the average after learning more and more, the share of the benefit, and how often it leaves out a
green it has already found (real people: 7.9% at guess 3).

  python research/versions.py        about 5 minutes on 10 cores, writes research/versions.json
"""
import json
import time
from multiprocessing import Pool

import numpy as np

import data
import match
import order
import results
from habits import habits
from player import FAILED, IX, Player

FORGETS_ALL = dict(green=1, yellow=1)                   # greens and yellows go too, not just the greys
SECOND = [dict(vocab=.5, recall=4.25, spread=2, cue=.5, slip=.35, tactics=1, sense=1, patience=10),
          dict(vocab=0, recall=3.37, spread=1, cue=.25, slip=.41, tactics=1, sense=.3, patience=3),
          dict(vocab=0, recall=3.68, spread=2, cue=.25, slip=.32, tactics=.3, sense=.3, patience=3),
          dict(vocab=-.5, recall=2.11, spread=1, cue=.25, slip=.26, tactics=.1, sense=.3, patience=3),
          dict(vocab=0, recall=2.29, spread=2, cue=0, slip=.4, tactics=1, sense=.3, patience=3),
          dict(vocab=1, recall=1.93, spread=2, cue=.5, slip=.26, tactics=1, sense=.3, patience=3)]
VERSIONS = {
    "1": [dict(vocab=.5, recall=4, spread=.5, tactics=.3, sense=.3, patience=3, **FORGETS_ALL)],
    "2": [dict(s, **FORGETS_ALL) for s in SECOND],
    "3": [dict(s, **FORGETS_ALL, timing=(.2, .7, .8)) for s in SECOND],      # forgets mostly at guesses 4 and 5
    "4": results.REALISTIC,
}
POINTS = ["nothing", "opener", 0, 10, 50, 261]
PEOPLE, HABIT_PEOPLE = 24, 72


def run(job):
    kind, v, x, seed = job
    settings = VERSIONS[v][seed % len(VERSIONS[v])]
    if kind == "habits":
        return job, match.games(results.W, seed, settings, x)
    who = Player(results.W, seed, **settings)
    return job, [who.play(a, order.plan(results.ORDER, x))[0] for a in results.some_answers(seed)]


if __name__ == "__main__":
    t0 = time.time()
    number, answer, _ = data.days()
    gridded = tuple(IX[w] for n, w in zip(number, answer) if 210 <= n <= 251)
    jobs = ([("curve", v, k, s) for s in range(PEOPLE) for v in VERSIONS for k in POINTS]
            + [("habits", v, gridded, s) for s in range(HABIT_PEOPLE) for v in VERSIONS])
    with Pool(data.CORES, initializer=results.start) as pool:
        got = dict(pool.imap_unordered(run, jobs))
    out = {}
    for v in VERSIONS:
        t = [[got["curve", v, k, s] for s in range(PEOPLE)] for k in POINTS]
        turns, g = np.array([[np.mean(x) for x in row] for row in t]), np.random.default_rng(0)
        resample = [results.share(turns[:, g.integers(0, PEOPLE, PEOPLE)].mean(1)) for _ in range(2000)]
        h = habits([(p, rows) for s in range(HABIT_PEOPLE) for p, (x, rows) in zip(gridded, got["habits", v, gridded, s]) if x != FAILED])
        out[v] = dict(average=turns.mean(1).round(3).tolist(), share=results.share(turns.mean(1)).round(1).tolist(), error=np.std(resample, 0).round(1).tolist(),
                      lost=[round(100 * float(np.mean([np.mean(np.array(x) == FAILED) for x in row])), 1) for row in t], dropped_green=h["dropped green"].round(1).tolist())
        print(f"version {v}", *(f"\n  {k:14}{x}" for k, x in out[v].items()))
    (data.ROOT / "research" / "versions.json").write_text(json.dumps(out, indent=1) + "\n")
    print(f"done in {time.time() - t0:.0f}s")
