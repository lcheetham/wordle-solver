"""Habits that show in the colours alone, so they can be measured in real shared scores and simulated games alike.

  dropped green   a green already found is left out
  lost yellow     every green is kept, but there are fewer coloured squares than an earlier guess had
  no progress     exactly the same colours as the guess before
"""
from collections import defaultdict

import numpy as np

NAMES = ["dropped green", "lost yellow", "no progress"]


def habits(games):
    """games: (puzzle, colours of each guess). Returns {name: % at guesses 2 to 5}, out of the guesses where it could happen.
    Every puzzle counts equally."""
    did, could, count = (defaultdict(lambda: np.zeros((3, 7))), defaultdict(lambda: np.zeros((3, 7))), defaultdict(int))
    for n, rows in games:
        green, most = set(), 0
        for t, row in enumerate(rows, 1):
            hits = 5 - row.count("B")
            if t > 1:
                drop = any(row[i] != "G" for i in green)
                did[n][:, t] += drop, not drop and hits < most, row == rows[t - 2]
                could[n][:, t] += bool(green), most > len(green), 1
            green |= {i for i, c in enumerate(row) if c == "G"}
            most = max(most, hits)
        count[n] += 1
    a, b = (sum(x[n] / count[n] for n in count) for x in (did, could))
    return {k: 100 * a[i, 2:6] / np.maximum(b[i, 2:6], 1e-9) for i, k in enumerate(NAMES)}
