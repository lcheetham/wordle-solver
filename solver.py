"""Wordle solver with a pluggable prior over answers.

Two scoring rules:
  f is None -> greedy: maximise entropy of the feedback distribution.
  f given   -> minimise expected guesses: 1 + sum_{b != win} P(b) * f(H_b),
               where f(H) estimates guesses still needed (including the next one)
               from a position whose remaining distribution has entropy H.
"""
import numpy as np

from matrix import get_matrix
from wordle import ALL_GREEN, load_words

WORDS, N_ANSWERS = load_words()
PRIORS = ("uniform", "answers", "soft")


def make_prior(kind, eps=0.01):
    """Unnormalised weight per word. Index order: original answers, then allowed-only."""
    if kind not in PRIORS:
        raise ValueError(f"prior must be one of {PRIORS}")
    w = np.ones(len(WORDS))
    if kind == "answers":
        w[N_ANSWERS:] = 0.0
    elif kind == "soft":
        w[N_ANSWERS:] = eps
    return w


def state_entropy(w):
    p = w / w.sum()
    return float(-(p * np.log2(p)).sum())


def _bucket_sums(M, cand, values, budget=5_000_000):
    """For each chunk of guesses, yield (start, [S_v for v in values]).

    S_v[g, pattern] = sum of v over the candidates that give `pattern` against
    guess g. One bincount covers a whole chunk of guesses by offsetting each
    guess's patterns into its own block of 243.
    """
    n_guess, k = M.shape[0], len(cand)
    rows = max(1, budget // k)
    for s in range(0, n_guess, rows):
        sub = M[s:s + rows, cand].astype(np.int64)        # (g, k)
        g = sub.shape[0]
        flat = (np.arange(g)[:, None] * 243 + sub).ravel()
        yield s, [
            np.bincount(flat, weights=np.tile(v, g), minlength=g * 243).reshape(g, 243)
            for v in values
        ]


def entropies(M, cand, w):
    """Entropy (bits) of the feedback distribution, for every guess."""
    H = np.empty(M.shape[0])
    W = w.sum()
    for s, (S0,) in _bucket_sums(M, cand, [w]):
        p = S0 / W
        logp = np.zeros_like(p)
        np.log2(p, out=logp, where=p > 0)
        H[s:s + len(p)] = -(p * logp).sum(axis=1)
    return H


def expected_costs(M, cand, w, f):
    """Expected total guesses from here, for every guess.

    Entropy of each bucket's posterior, from two sums per bucket:
        S0 = sum w,  S1 = sum w log2 w
        H_b = log2 S0 - S1 / S0
    (expand -sum p log p with p = w / S0). So every bucket of every guess
    costs two bincounts, no per-bucket loops.
    """
    W = w.sum()
    wlogw = w * np.log2(w)
    cost = np.empty(M.shape[0])
    for s, (S0, S1) in _bucket_sums(M, cand, [w, wlogw]):
        nz = S0 > 0
        H = np.zeros_like(S0)
        H[nz] = np.maximum(np.log2(S0[nz]) - S1[nz] / S0[nz], 0.0)
        later = f(H) * (S0 / W)
        later[~nz] = 0.0
        later[:, ALL_GREEN] = 0.0   # this guess was the answer: nothing more to pay
        cost[s:s + len(S0)] = 1.0 + later.sum(axis=1)
    return cost


def best_guess(M, cand, w, rng, f=None):
    if len(cand) == 1:
        return int(cand[0])
    score = -entropies(M, cand, w) if f is None else expected_costs(M, cand, w, f)
    # Tie-break 1: among equally good guesses, prefer the one most likely to be the answer.
    p_self = np.zeros(len(score))
    p_self[cand] = w / w.sum()
    top = np.flatnonzero(score <= score.min() + 1e-9)
    top = top[p_self[top] >= p_self[top].max() - 1e-12]
    # Tie-break 2: still tied -> random. Taking the lowest index would favour the
    # original answers (listed first in WORDS), leaking the answer list into "uniform".
    return int(rng.choice(top))


class Solver:
    def __init__(self, prior="uniform", eps=0.01, M=None, f=None, seed=0):
        self.M = get_matrix() if M is None else M
        self.w = make_prior(prior, eps)
        self.f = f
        self.rng = np.random.default_rng(seed)
        # Zero-weight words never become candidates: for "answers" this is the
        # 12,972 x 2,315 slice. Every word stays available as a guess (rows).
        self.start = np.flatnonzero(self.w > 0)
        self.memo = {}   # history -> (guess or None, entropy of that position)

    def candidates(self, history):
        cand = self.start
        for g, p in history:
            cand = cand[self.M[g, cand] == p]
        return cand

    def choose(self, cand, wc, turn):
        return best_guess(self.M, cand, wc, self.rng, self.f)

    def _node(self, history):
        """Play is deterministic given the history, so each position is solved once."""
        key = tuple(history)
        if key not in self.memo:
            cand = self.candidates(key)
            if len(cand) == 0:
                self.memo[key] = (None, 0.0)
            else:
                wc = self.w[cand]
                guess = self.choose(cand, wc, turn=len(key) + 1)
                self.memo[key] = (guess, state_entropy(wc))
        return self.memo[key]

    def next_guess(self, history=()):
        return self._node(history)[0]

    def play(self, answer, max_turns=20, trace=None):
        """Turns to solve the word at index `answer`, or None if stuck.

        If `trace` is a list, append (H of each position visited, guesses it
        still took including that turn's) for fitting f.
        """
        history, visited = [], []
        for turn in range(1, max_turns + 1):
            g, H = self._node(history)
            if g is None:
                return None
            visited.append(H)
            p = int(self.M[g, answer])
            if p == ALL_GREEN:
                if trace is not None:
                    trace.extend((h, turn - i) for i, h in enumerate(visited))
                return turn
            history.append((g, p))
        return None


MAX_TURNS = 6


class LookaheadSolver(Solver):
    """Plays the end-game out exactly instead of trusting the f(H) estimate.

    With many words left, same as Solver (fast one-step scoring with f).
    Once `threshold` or fewer candidates remain, it searches: for each of the
    `beam` best-looking guesses (plus the likeliest candidates, which can win
    outright) it tries every colour result and recurses to the end of the game.
    Cost = guesses used + `penalty` if the game ends after turn 6, so it takes
    a safe route over a risky one whenever there's a real chance of losing.
    `opener` fixes the first word: the one-step score can't see far enough to pick the best one.
    """

    def __init__(self, *args, threshold=50, beam=10, pool=200, penalty=10.0, opener=None, **kwargs):
        super().__init__(*args, **kwargs)
        if self.f is None:
            raise ValueError("LookaheadSolver needs a learned f for its shortlist")
        self.threshold, self.beam, self.pool, self.penalty = threshold, beam, pool, penalty
        self.opener = None if opener is None else WORDS.index(opener)
        self.search_memo = {}

    def choose(self, cand, wc, turn):
        if turn == 1 and self.opener is not None:
            return self.opener
        if len(cand) > self.threshold:
            return super().choose(cand, wc, turn)
        # Score all 12,972 guesses once at the start of the end-game, keep the best
        # `pool` of them plus the candidates, and search only within that pool.
        # Every later position is a subset of this one, so the same guesses stay useful.
        score = expected_costs(self.M, cand, wc, self.f)
        self._guess_pool = np.union1d(np.argsort(score, kind="stable")[:self.pool], cand)
        self._M_pool = self.M[self._guess_pool]
        return self._search(cand, turn)[1]

    def _shortlist(self, cand, w):
        score = expected_costs(self._M_pool, cand, w, self.f)
        perm = self.rng.permutation(len(score))           # random order among exact ties
        order = perm[np.argsort(score[perm], kind="stable")]
        picks = [int(self._guess_pool[i]) for i in order[:self.beam]]
        for c in cand[np.argsort(-w, kind="stable")[:3]]:
            if int(c) not in picks:
                picks.append(int(c))
        return picks

    def _search(self, cand, turn):
        """(expected cost from here, best guess) for this candidate set at this turn."""
        key = (cand.tobytes(), turn)
        if key in self.search_memo:
            return self.search_memo[key]
        w = self.w[cand]
        W = w.sum()
        late = self.penalty if turn > MAX_TURNS else 0.0
        if len(cand) == 1:
            result = (1.0 + late, int(cand[0]))
        elif turn > MAX_TURNS + 2:
            # Far past losing already: stop searching, estimate the rest.
            result = (float(self.f(np.array(state_entropy(w)))) + self.penalty, int(cand[np.argmax(w)]))
        else:
            result = (np.inf, None)
            for g in self._shortlist(cand, w):
                pats = self.M[g, cand]
                total, useless = 0.0, False
                for p in np.unique(pats):
                    in_b = pats == p
                    pb = w[in_b].sum() / W
                    if p == ALL_GREEN:
                        total += pb * late                 # won on this guess
                    elif in_b.all():
                        useless = True                     # guess tells us nothing
                        break
                    else:
                        total += pb * self._search(cand[in_b], turn + 1)[0]
                if not useless and 1.0 + total < result[0] - 1e-12:
                    result = (1.0 + total, g)
        self.search_memo[key] = result
        return result
