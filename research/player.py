"""Simulated players who go wrong the way people do. With no settings, this is the strong player in person.py.

  vocab     Which answers they know. Each player rolls once for every word, using the share of people
            who know it, moved up or down by `vocab`.
  recall    Whether a word they know comes to mind this turn: the more often it's used, the likelier.
            `recall` is the usage score at which it's fifty-fifty, and `spread` is how gradual that is.
            `cue` makes it easier for every letter of the answer already found.
  slip      The chance, on guesses 3 to 5, that they forget what one earlier guess told them. They always
            lose its greys. `green` and `yellow` are the chances that they lose its greens and yellows.
            `timing` scales it for each of those guesses (only version 3 uses that, see versions.py).
  tactics   Whether they notice they should split a trap. The chance of missing it is exp(-cost / tactics),
            where cost is what missing it would lose, so obvious ones get noticed.
  sense     How well they guess words they don't know when nothing comes to mind. They type strings that
            look like English, judged by letter triples in the words they do know. Wordle refuses
            non-words for free. After `patience` refusals they play a known word with as many untried
            letters as possible (keeping the greens, except for a `green` chance of dropping them).

The six settings used for the results are in realistic.json, found by match.py.
"""
from collections import Counter
from functools import cached_property
from statistics import NormalDist

import numpy as np

import data
from matrix import get_matrix, to_codes
from person import LAST, NEVER, Person, score
from sheet_stages import SPLIT
from solver import N_ANSWERS, WORDS
from wordle import ALL_GREEN, decode

FAILED = 7                                # a lost game counts as 7 guesses
IX = {w: i for i, w in enumerate(WORDS)}


def letter_model(codes):
    """log P(letter | the two before it), blended with shorter contexts. 26 marks a word's edge."""
    e = np.full(len(codes), 26)
    s = [e, e, *codes.T, e]
    T = np.zeros((27, 27, 27))
    for a, b, c in zip(s, s[1:], s[2:]):
        np.add.at(T, (a, b, c), 1)
    U = T.sum((0, 1)) + .5
    B = T.sum(0)
    B = (B + 5 * U / U.sum()) / (B.sum(1, keepdims=True) + 5)
    return np.log((T + 5 * B) / (T.sum(2, keepdims=True) + 5))


def strings(seen, L):
    """Every string of five letters, real or not, that fits the colours so far, and how much
    each looks like a word. Worked out on a grid with one axis per place, which is much quicker."""
    ok, low, high = np.ones((5, 26), bool), np.zeros(26, int), np.full(26, 5)
    for g, p in seen:
        g, p = to_codes([WORDS[g]])[0], decode(int(p))
        for c in set(g.tolist()):
            low[c] = max(low[c], sum(x == c and m != "B" for x, m in zip(g, p)))
            if any(x == c and m == "B" for x, m in zip(g, p)):
                high[c] = sum(x == c and m != "B" for x, m in zip(g, p))
        for i, m in enumerate(p):
            if m == "G":
                ok[i] &= np.arange(26) == g[i]
            else:
                ok[i, g[i]] = False
    ok[:, high == 0] = False
    letters = [np.flatnonzero(o) for o in ok]
    along = lambda i, v: v.reshape([-1 if k == i else 1 for k in range(5)])
    keep = np.ones([len(x) for x in letters], bool)
    for c in np.flatnonzero((low > 0) | ((high < 5) & (high > 0))):
        n = sum(along(i, (x == c).astype(np.int8)) for i, x in enumerate(letters))
        keep &= (n >= low[c]) & (n <= high[c])
    edge, total = np.array([26]), np.zeros(keep.shape, np.float32)
    ctx = [edge, edge, *letters, edge]
    for i in range(6):                              # letter i given the two before it
        part = L[np.ix_(*ctx[i:i + 3])].astype(np.float32)
        shape = [1] * 5
        for k, size in zip((i - 2, i - 1, i), part.shape):
            if 0 <= k < 5:
                shape[k] = size
        total = total + part.reshape(shape)
    at = np.nonzero(keep)
    return np.stack([x[j] for x, j in zip(letters, at)], 1), total[at]


def letters_found(seen):
    """How many of the answer's five letters the colours so far have shown, green or yellow."""
    most = {}
    for g, p in seen:
        here = Counter(c for c, m in zip(WORDS[g], decode(int(p))) if m != "B")
        for c, n in here.items():
            most[c] = max(most.get(c, 0), n)
    return sum(most.values())


class World:
    """What every person shares."""
    def __init__(self):
        self.M = np.ascontiguousarray(get_matrix()[:, :N_ANSWERS])
        self.ideal = Person(SPLIT, self.M)
        self.costs = {}

    @cached_property
    def words(self):                                        # only realistic players need the downloaded data
        return data.words()

    def cost(self, cand, split, turn):
        """What is lost, on average, by guessing one of `cand` rather than splitting."""
        key = (cand.tobytes(), split.tobytes(), turn)
        if key not in self.costs:
            some = lambda gs: gs if len(cand) <= 20 else gs[::len(gs) // 6 + 1]      # a few guesses will do in big positions
            a, b = (np.mean([score(self.ideal.after(g, cand, turn)) for g in some(gs)]) for gs in (cand, split))
            self.costs[key] = (a - b) / len(cand)
        return self.costs[key]


class Player:
    def __init__(self, world, seed, vocab=None, recall=None, spread=.5, cue=0, slip=0, green=0, yellow=0,
                 tactics=None, sense=1, patience=10, timing=(1, 1, 1)):
        self.w, self.rng = world, np.random.default_rng(seed)
        self.recall, self.spread, self.cue = recall, spread, cue
        self.slip, self.green, self.yellow, self.timing = slip, green, yellow, timing
        self.tactics, self.sense, self.patience = tactics, sense, patience
        self.knows = np.ones(N_ANSWERS, bool)
        # Always roll, so the same person gets the same luck whatever else is switched on.
        roll = np.array([NormalDist().inv_cdf(u) for u in self.rng.uniform(1e-12, 1, N_ANSWERS)])
        if vocab is not None:
            self.knows = world.words[0] + vocab > roll
        self.known = np.flatnonzero(self.knows)
        self.model, self.splits, self.shapes, self.held = None, {}, {}, 0

    def to_mind(self, fits, seen):
        """The words that fit which they think of this turn. Three goes, then nothing."""
        fits = fits[self.knows[fits]]
        if self.recall is None or not len(fits):
            return fits
        easier = self.cue * letters_found(seen) if self.cue else 0
        springs = 1 / (1 + np.exp((self.recall - easier - self.w.words[1][fits]) / self.spread))
        for _ in range(3):
            got = fits[self.rng.random(len(fits)) < springs]
            if len(got):
                return got
        return fits[:0]

    def splitters(self, cand):
        key = cand.tobytes()
        if key not in self.splits:
            P, out = self.w.ideal, None
            C = P.codes[cand]
            differs = (C != C[0]).any(axis=0)
            if len(cand) >= P.split.get(int(5 - differs.sum()), NEVER):
                hits = P.has[:, np.unique(C[:, differs])].sum(axis=1) * self.knows
                if hits.max() >= 2:
                    g = np.flatnonzero(hits == hits.max())
                    S = self.w.M[g][:, cand]
                    g = g[(S != S[:, :1]).any(axis=1)]
                    out = g if len(g) else None
            self.splits[key] = out
        return self.splits[key]

    def draw(self, look, upto):
        """Up to `patience` different strings, each drawn in proportion to exp(look)."""
        tried = []
        if len(look) > 500:                         # quick, but stalls if a few strings dominate
            for u in self.rng.random(4 * self.patience):
                i = min(int(np.searchsorted(upto, u * upto[-1], side="right")), len(look) - 1)
                if i not in tried:
                    tried.append(i)
                    yield i
                    if len(tried) == self.patience:
                        return
        order = look + self.rng.gumbel(size=len(look))      # the same odds, over what's left
        order[tried] = -np.inf
        yield from np.argsort(-order)[:min(self.patience, len(look)) - len(tried)]

    def invent(self, seen):
        """Nothing comes to mind: try strings that look like words until the game takes one."""
        if self.model is None:
            self.model = letter_model(self.w.ideal.codes[self.known])
        key = tuple(seen)
        if key not in self.shapes:
            X, look = strings(seen, self.model)
            self.held += len(X)
            if self.held > 1e7:                                 # keep memory in check
                self.shapes, self.held = {}, len(X)
            look = self.sense * (look - look.max()).astype(float)
            self.shapes[key] = X.astype(np.int8), look, np.cumsum(np.exp(look))
        for i in self.draw(*self.shapes[key][1:]):
            g = IX.get("".join(chr(97 + c) for c in self.shapes[key][0][i]))
            if g is not None:
                return g
        used = np.zeros(26, np.int16)
        for g, _ in seen:
            used[to_codes([WORDS[g]])[0]] = 1
        known = self.known
        if self.green < 1 and self.rng.random() >= self.green:      # stuck, but they keep the greens
            ok = np.ones(len(known), bool)
            for g, p in seen:
                at = np.array(list(decode(int(p)))) == "G"
                ok &= (self.w.ideal.codes[known][:, at] == to_codes([WORDS[g]])[0][at]).all(axis=1)
            ok[np.isin(known, [g for g, _ in seen])] = False
            known = known[ok] if ok.any() else known
        fresh = self.w.ideal.has[known] @ (1 - used)
        return known[self.rng.choice(np.flatnonzero(fresh == fresh.max()))]

    def still_knows(self, g, p):
        """Answers that respect whichever greens and yellows of this guess they do remember."""
        C, word, colours = self.w.ideal.codes[:N_ANSWERS], to_codes([WORDS[g]])[0], np.array(list(decode(int(p))))
        ok, G, Y = np.ones(N_ANSWERS, bool), colours == "G", colours == "Y"
        if self.rng.random() >= self.green:
            ok &= (C[:, G] == word[G]).all(axis=1)
        if self.rng.random() >= self.yellow:
            for c in word[Y]:
                ok &= (C == c).any(axis=1)
        return ok

    def forget(self, seen):
        """What seems to fit when one earlier guess and its colours slip their mind."""
        gone = self.rng.integers(len(seen))
        fits = np.ones(N_ANSWERS, bool)
        for i, (g, p) in enumerate(seen):
            if i != gone:
                fits &= self.w.M[g] == p
            elif self.green < 1 or self.yellow < 1:
                fits &= self.still_knows(g, p)
            if g < N_ANSWERS:
                fits[g] = False
        return np.flatnonzero(fits)

    def choose(self, fits, seen, turn):
        if self.slip and len(seen) > 1 and turn < LAST and self.rng.random() < self.slip * self.timing[turn - 3]:
            fits = self.forget(seen)
        cand = self.to_mind(fits, seen)
        if not len(cand):
            return self.invent(seen)
        split = self.splitters(cand) if turn < LAST else None
        if split is not None and self.tactics is not None:
            cost = self.w.cost(cand, split, turn)
            if cost > 0 and self.rng.random() < np.exp(-cost / self.tactics):
                split = None
        return self.rng.choice(cand if split is None else split)

    def play(self, answer, plan):
        """(guesses taken or FAILED, colours of every guess). `plan` maps the colours so far to a memorised word, or None."""
        fits, seen = np.arange(N_ANSWERS), []
        for turn in range(1, LAST + 1):
            g = plan(tuple(p for _, p in seen))
            if g is None:
                g = self.choose(fits, seen, turn)
            p = int(self.w.M[g, answer])
            seen.append((g, p))
            if p == ALL_GREEN:
                return turn, [decode(q) for _, q in seen]
            fits = fits[self.w.M[g, fits] == p]
        return FAILED, [decode(q) for _, q in seen]


def opener_only(g):
    """A plan with one memorised word."""
    return lambda colours: None if colours else g
