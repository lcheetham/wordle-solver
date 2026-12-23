"""Find realistic players: try random settings and keep the ones whose results look most like real people's.

Scores are matched on the odd-numbered puzzles of 2022, in three groups of answers by how common the word is.
Habits are matched to the shared grids. results.py tests the winners on the even-numbered puzzles.

  python research/match.py [settings] [people] [seed]      about a minute. 40 3 1 gives realistic.json
"""
import json
import sys
from multiprocessing import Pool

import numpy as np

import data
from habits import habits
from player import FAILED, IX, Player, World, opener_only

# The five most popular openers, and their share of games (New York Times, see README.md)
OPENERS = dict(adieu=8, stare=4.3, slate=3.9, audio=3.6, **{"raise": 3.1})
OPEN, SHARE = [IX[o] for o in OPENERS], np.array(list(OPENERS.values())) / sum(OPENERS.values())


def start():
    global W
    W = World()


def games(world, seed, settings, answers):
    """One person's games, each with a popular opener."""
    who, g = Player(world, seed, **settings), np.random.default_rng(seed + 99)
    return [who.play(a, opener_only(g.choice(OPEN, p=SHARE))) for a in answers]


def run(job):
    k, seed, settings, answers = job
    return k, games(W, seed, settings, answers)


def shares(turns):
    """Share of games solved in 2 to 6 guesses and lost, leaving out guess 1."""
    n = np.bincount(turns, minlength=8)[2:8]
    return n / n.sum()


def candidate(g):
    sense, patience = [(1, 10), (.3, 3)][int(g.random() < .5)]
    return dict(vocab=float(g.choice([0, .5])), recall=round(g.uniform(2, 4.5), 2), spread=float(g.choice([1, 2])),
                cue=float(g.choice([0, .25, .5])), slip=round(g.uniform(.1, .8), 2), yellow=float(g.choice([0, .25, .5])),
                green=float(g.choice([0, .1, .25])), tactics=float(g.choice([1, 3, 10])), sense=sense, patience=patience)


if __name__ == "__main__":
    n, people, seed = (int(x) for x in (sys.argv[1:] + ["40", "3", "1"][len(sys.argv) - 1:]))
    number, answer, real = data.days()
    odd, a = number % 2 == 1, np.array([IX[w] for w in answer])
    usage = data.words()[1][a]
    edges = np.quantile(usage, [0, 1 / 3, 2 / 3, 1])
    group = np.clip(np.searchsorted(edges, usage, side="right") - 1, 0, 2)[odd]        # rare, middling, common
    a, real, target = a[odd], real[odd], habits(data.grids())

    g = np.random.default_rng(seed)
    tried, played = [candidate(g) for _ in range(n)], [[] for _ in range(n)]
    with Pool(data.CORES, initializer=start) as pool:
        for k, x in pool.imap_unordered(run, [(k, s, c, a.tolist()) for s in range(people) for k, c in enumerate(tried)]):
            played[k].append(x)

    ranked = []
    for settings, x in zip(tried, played):
        turns = np.array([[t for t, _ in p] for p in x])
        off = []
        for i in range(3):
            r = real[group == i][:, 1:].sum(0)
            off.append(50 * abs(shares(turns[:, group == i].ravel()) - r / r.sum()).sum())
        h = habits([(0, rows) for p in x for t, rows in p if t != FAILED])
        miss = {k: abs(h[k][1:] - target[k][1:]).mean() for k in h}
        ranked.append((np.mean(off) + miss["dropped green"] + .5 * miss["lost yellow"] + .5 * miss["no progress"], np.mean(off), settings))
    ranked.sort(key=lambda r: r[0])
    for total, scores, settings in ranked[:6]:
        print(f"off by {total:.1f} ({scores:.1f} from scores)  {json.dumps(settings)}")
    (data.FOLDER / "matched.json").write_text(json.dumps([r[2] for r in ranked[:6]]))
    print("written to cache/research/matched.json. The results use research/realistic.json.")
