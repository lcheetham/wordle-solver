"""The simulated person who finishes a game after the cheat sheet runs out.

They know every word on the original answer list and read colours perfectly. Then:
  split   if at least `split[k]` words still fit and those words agree in k places,
          they don't guess one of them. They play a common word containing as many
          as possible of the letters that differ (any of the equally good ones).
          Never on guess 6, where only a possible answer can win.
  guess   otherwise they play one of the words that fit, at random.
There is no lookahead: these are habits, not a search. Scores are exact averages
over every random choice, worked out position by position, so there is no noise.
"""
import numpy as np

from matrix import get_matrix, to_codes
from solver import N_ANSWERS, WORDS
from wordle import ALL_GREEN

LAST = 6
LOSS = 10          # a lost game counts as this many extra guesses, as in play.py
NEVER = 10 ** 9


class Person:
    def __init__(self, split, M=None):
        self.M = np.ascontiguousarray((get_matrix() if M is None else M)[:, :N_ANSWERS])
        self.split = split                                   # {places in common: words needed}
        self.codes = to_codes(WORDS[:N_ANSWERS])
        self.has = np.stack([(self.codes == c).any(axis=1) for c in range(26)], axis=1).astype(np.int16)
        self.memo, self.split_memo = {}, {}

    def splitters(self, cand):
        key = cand.tobytes()
        if key not in self.split_memo:
            C = self.codes[cand]
            differs = (C != C[0]).any(axis=0)
            out = None
            if len(cand) >= self.split.get(int(5 - differs.sum()), NEVER):
                hits = self.has[:, np.unique(C[:, differs])].sum(axis=1)
                if hits.max() >= 2:
                    g = np.flatnonzero(hits == hits.max())
                    P = self.M[g][:, cand]
                    g = g[(P != P[:, :1]).any(axis=1)]        # must tell them something
                    out = g if len(g) else None
            self.split_memo[key] = out
        return self.split_memo[key]

    def after(self, guess, cand, turn):
        """[turns, losses] summed over the answers in cand, if `guess` is played as guess number `turn`."""
        p = self.M[guess, cand]
        order = np.argsort(p, kind="stable")
        p, sub = p[order], cand[order]
        cuts = np.flatnonzero(np.diff(p)) + 1
        total = np.zeros(2)
        for a, b in zip(np.r_[0, cuts], np.r_[cuts, len(p)]):
            total += (turn, turn > LAST) if p[a] == ALL_GREEN else self.value(sub[a:b], turn + 1)
        return total

    def value(self, cand, turn):
        """The same, for a person about to make guess number `turn` with `cand` still possible."""
        n = len(cand)
        if n == 1:
            return np.array([turn, turn > LAST], float)
        if n == 2:
            return np.array([2 * turn + 1, (turn > LAST) + (turn + 1 > LAST)], float)
        key = (cand.tobytes(), turn)
        if key not in self.memo:
            g = self.splitters(cand) if turn < LAST else None
            g = cand if g is None else g
            self.memo[key] = sum(self.after(x, cand, turn) for x in g) / len(g)
        return self.memo[key]

    def fixed(self, words, cand=None, turn=1):
        """Play `words` in order whatever happens (stopping if one wins or only one word fits), then carry on."""
        cand = np.arange(N_ANSWERS) if cand is None else cand
        if not words or (len(cand) == 1 and turn > 1):
            return self.value(cand, turn)
        p, total = self.M[words[0], cand], np.zeros(2)
        for q in np.unique(p):
            sub = cand[p == q]
            total += (len(sub) * turn, 0) if q == ALL_GREEN else self.fixed(words[1:], sub, turn + 1)
        return total


def score(total):
    return total[..., 0] + LOSS * total[..., 1]
