"""The best order to learn the cheat sheet's rules in, and what each one is worth to the strong player.

At every step it adds whichever rule saves the most: a grouped rule, a second word, or a third word. A third
word only counts once you play the second word it follows. A second word can be worth learning mainly for the
third words it opens up, so those are judged together. Everything is exact, for the player in person.py.

  python research/order.py        needs cache/sheet_stages.json (python sheet_stages.py), writes cache/research/order.json
"""
import json

import numpy as np

import data
from matrix import get_matrix
from person import Person, score
from sheet_stages import SPLIT
from solver import N_ANSWERS, WORDS
from wordle import decode

OPENER = "crane"
IX = {w: i for i, w in enumerate(WORDS)}
CODE = {decode(i): i for i in range(243)}


def learn(d, me):
    """[(rule, turns, losses)] over all answers, from no rules to the whole sheet, best first."""
    M, O = me.M, IX[OPENER]
    fits = {p: np.flatnonzero(M[O] == CODE[p]) for p in d["second"]}
    after = {}

    def cost(p, w):
        if (p, w) not in after:
            after[p, w] = me.after(IX[w], fits[p], 2)
        return after[p, w]

    thirds = {p: [] for p in fits}
    for p, g, q, w, *_ in d["thirds"]:
        assert g == d["second"][p]
        c = fits[p][M[IX[g], fits[p]] == CODE[q]]
        thirds[p].append((me.value(c, 3) - me.after(IX[w], c, 3), ("third", p, g, q, w)))
    for t in thirds.values():
        t.sort(key=lambda x: score(x[0]))               # biggest saving last, so pop() takes it
    groups = [("group", m, w, tuple(cases)) for m, w, cases in d["groups"]]
    learned, known = [], set()

    def word(p, extra=()):
        if p in known:
            return d["second"][p]
        g = [g for g in (*learned, *extra) if p in g[3]]
        return min(g, key=lambda g: len(g[3]))[2] if g else d["default"]

    total = sum(cost(p, d["default"]) for p in fits) + (1, 0)          # + the game the opener wins
    path = [(None, *total)]
    while True:
        options = []
        for g in groups:
            if g not in learned:
                gain = sum(cost(p, word(p)) - cost(p, word(p, [g])) for p in g[3] if p not in known)
                options.append((score(np.asarray(gain, float)), g, gain))
        for p in fits:
            t = thirds[p]
            if word(p) == d["second"][p]:
                if t:
                    options.append((score(t[-1][0]), t[-1][1], t[-1][0]))
            else:
                gain = cost(p, word(p)) - cost(p, d["second"][p])
                run = np.cumsum([score(gain)] + [score(x[0]) for x in t[::-1]])
                options.append(((run / np.arange(1, len(run) + 1)).max(), ("second", p, d["second"][p]), gain))
        options = [o for o in options if o[0] > 1e-9]
        if not options:
            return path
        _, rule, gain = max(options, key=lambda o: o[0])
        if rule[0] == "group":
            learned.append(rule)
        elif rule[0] == "second":
            known.add(rule[1])
        else:
            thirds[rule[1]].pop()
        total = total - gain
        path.append((rule, *total))


def plan(order, k):
    """What someone plays from memory after learning "nothing", the "opener", or the opener, second word and first k rules."""
    if k == "nothing":
        return lambda colours: None
    first = IX[OPENER]
    if k == "opener":
        return lambda colours: None if colours else first
    rules, second = order["rules"][:k], {}
    for _, _, w, cases in sorted((r for r in rules if r[0] == "group"), key=lambda r: -len(r[3])):    # the more exact rule wins
        second.update({CODE[p]: IX[w] for p in cases})
    second.update({CODE[r[1]]: IX[r[2]] for r in rules if r[0] == "second"})
    third = {(CODE[r[1]], CODE[r[3]]): IX[r[4]] for r in rules if r[0] == "third"}
    default = IX[order["second"]]
    return lambda colours: first if not colours else second.get(colours[0], default) if len(colours) == 1 else third.get(colours)


if __name__ == "__main__":
    me = Person(SPLIT, get_matrix())
    d = json.loads((data.ROOT / "cache" / "sheet_stages.json").read_text())["normal"]
    path = learn(d, me)
    m = np.array([[t, l] for _, t, l in path]) / N_ANSWERS
    end = d["stats"][3]
    assert abs(m[-1, 0] - end["mean"]) < 1e-6 and abs(m[-1, 1] - end["lost"]) < 1e-6, (m[-1], end)
    alone = {w: (me.fixed([IX[w]]) / N_ANSWERS)[0] for w in (OPENER, "slate")}
    data.FOLDER.mkdir(parents=True, exist_ok=True)
    (data.FOLDER / "order.json").write_text(json.dumps({"second": d["default"], "alone": alone, "mean": m[:, 0].tolist(),
                                                        "lost": m[:, 1].tolist(), "rules": [r for r, *_ in path[1:]]}))
    print(f"{len(path) - 1} rules. Averages: " + ", ".join(f"{w} alone {x:.3f}" for w, x in alone.items())
          + f", + {d['default']} {m[0, 0]:.3f}, " + ", ".join(f"+ {k} rules {m[k, 0]:.3f}" for k in (10, 50, 100, len(path) - 1)))
