"""The main results in the write-up. Prints them and saves them to research/results.json, which chart.py draws from.

  python research/results.py        about 5 minutes on 10 cores. Same numbers every time.
"""
import json
import time
from multiprocessing import Pool

import numpy as np

import data
import match
import order
from habits import habits
from player import FAILED, IX, Player, World, opener_only
from solver import N_ANSWERS

REALISTIC = json.loads((data.ROOT / "research" / "realistic.json").read_text())
STRONG = [{}]
POINTS = ["nothing", "opener", 0, 10, 50, 100, 261]
PEOPLE = 24

# New York Times, 17 December 2023: extra guesses a year compared with SLATE, and share of games lost.
# First-guess wins are left out and a lost game counts as 7.5 guesses.
NYT_EXTRA = dict(slate=0, crane=17, stare=24, adieu=132)
NYT_LOST = dict(slate=.017, adieu=.036)


def start():
    global W, ORDER
    W, ORDER = World(), data.load("order")


def run(job):
    kind, x, seed = job
    if kind == "strong start":
        who = Player(W, seed)
        return job, [who.play(a, order.plan(ORDER, "nothing"))[0] for a in range(N_ANSWERS)]
    if kind in ("unseen", "habits", "strong habits"):
        settings = STRONG if kind == "strong habits" else REALISTIC
        return job, match.games(W, seed, settings[seed % len(settings)], x)
    who = Player(W, seed, **REALISTIC[seed % 6])                            # "curve" and "opener"
    plan = order.plan(ORDER, x) if kind == "curve" else opener_only(IX[x])
    return job, [who.play(a, plan)[0] for a in some_answers(seed)]


def some_answers(seed):
    """Each realistic player plays a quarter of the answers. The same quarter every time, so comparisons are fair."""
    return range(seed // 6 % 4, N_ANSWERS, 4)


def share(m):
    """% of the way from knowing nothing to knowing the whole sheet."""
    return 100 * (m[0] - m) / (m[0] - m[-1])


if __name__ == "__main__":
    t0 = time.time()
    number, answer, real = data.days()
    even, a = number % 2 == 0, np.array([IX[w] for w in answer])
    early = (number >= 210) & (number <= 251)                               # the puzzles in the shared grids
    unseen, gridded = tuple(a[even].tolist()), tuple(a[early].tolist())
    jobs = ([("curve", k, s) for s in range(PEOPLE) for k in POINTS] + [("opener", o, s) for s in range(PEOPLE) for o in NYT_EXTRA]
            + [("unseen", unseen, s) for s in range(PEOPLE)] + [("strong start", None, s) for s in range(200)]
            + [(k, gridded, s) for s in range(120) for k in ("habits", "strong habits")])
    got = {}
    with Pool(data.CORES, initializer=start) as pool:
        for n, (job, x) in enumerate(pool.imap_unordered(run, jobs), 1):
            got[job] = x
            if n % 50 == 0:
                print(f"{n}/{len(jobs)} ({time.time() - t0:.0f}s)", flush=True)
    everyone, out, g = range(PEOPLE), {}, np.random.default_rng(0)

    # The curve. The strong player's numbers are exact, apart from the start: random openers are too many to work through.
    learned = data.load("order")
    strong = np.array([np.mean([got["strong start", None, s] for s in range(200)]), learned["alone"]["crane"]] + [learned["mean"][k] for k in POINTS[2:]])
    turns = np.array([[np.mean(got["curve", k, s]) for s in everyone] for k in POINTS])              # point, person
    m = turns.mean(1)
    resample = [share(turns[:, g.integers(0, PEOPLE, PEOPLE)].mean(1)) for _ in range(2000)]
    out["curve"] = dict(learned=[0, 1, 2, 12, 52, 102, 263], strong=strong.round(3).tolist(), strong_share=share(strong).round(1).tolist(),
                        realistic=m.round(3).tolist(), realistic_share=share(m).round(1).tolist(), share_error=np.std(resample, 0).round(1).tolist())
    print("\nThings learned           " + "".join(f"{x:7}" for x in out["curve"]["learned"]))
    for k in ("strong", "strong_share", "realistic", "realistic_share", "share_error"):
        print(f"{k:25}" + "".join(f"{x:7.3f}" if k in ("strong", "realistic") else f"{x:7.1f}" for x in out["curve"][k]))
    print("CRANE alone minus SLATE alone, strong player:", round(learned["alone"]["crane"] - learned["alone"]["slate"], 3))

    # Openers against the New York Times
    print("\nOpener: slower than SLATE (real), lost (real)")
    base, out["openers"] = None, {}
    for o, extra in NYT_EXTRA.items():
        t = [np.array(got["opener", o, s], float) for s in everyone]
        keep = [np.array(some_answers(s)) != IX[o] for s in everyone]
        mean = np.array([np.where(x == FAILED, 7.5, x)[k].mean() for x, k in zip(t, keep)])
        base = mean if base is None else base
        r = dict(slower=round((mean - base).mean(), 3), real_slower=round(extra / 365, 3), lost=round(np.mean([(x == FAILED).mean() for x in t]), 3), real_lost=NYT_LOST.get(o))
        out["openers"][o] = r
        print(f"  {o}: {r['slower']:.3f} ({r['real_slower']:.3f}), {r['lost']:.1%}" + (f" ({r['real_lost']:.1%})" if r["real_lost"] else ""))

    # Puzzles the players weren't matched on
    t = np.array([[x for x, _ in got["unseen", unseen, s]] for s in everyone])
    r = real[even][:, 1:].sum(0) / real[even][:, 1:].sum()
    out["unseen"] = dict(average=round(float(match.shares(t.ravel()) @ np.arange(2, 8)), 2), real_average=round(float(r @ np.arange(2, 8)), 2),
                         correlation=round(float(np.corrcoef(t.mean(0), real[even] @ np.arange(1, 8))[0, 1]), 2))
    print("\nEven-numbered puzzles:", out["unseen"])

    # Habits
    def played(kind):
        return habits([(p, rows) for s in range(120) for p, (x, rows) in zip(gridded, got[kind, gridded, s]) if x != FAILED])
    out["habits"] = {k: {n: v.round(1).tolist() for n, v in h.items()} for k, h in
                     (("real", habits(data.grids())), ("realistic", played("habits")), ("strong", played("strong habits")))}
    print("\n% of guesses 2, 3, 4, 5")
    for k, h in out["habits"].items():
        print(f"  {k:10}" + "   ".join(f"{n} {v}" for n, v in h.items()))

    (data.ROOT / "research" / "results.json").write_text(json.dumps(out, indent=1) + "\n")
    print(f"\ndone in {time.time() - t0:.0f}s")
