"""python research/test_research.py      about half a minute, no downloads needed"""
import numpy as np

import data
from habits import habits
from player import FAILED, IX, Player, World, letter_model, opener_only, strings
from solver import N_ANSWERS, WORDS
from wordle import ALL_GREEN, decode

W = World()


def test_strong_player_matches_exact_scores():
    """With no settings, simulated games should average what person.py works out exactly."""
    crane, spilt = IX["crane"], IX["spilt"]
    exact = W.ideal.fixed([crane, spilt]) / N_ANSWERS
    # person.py stops following the plan once one word fits, so do the same here
    def plan_for(a):
        left = (W.M[crane] == W.M[crane, a]).sum()
        return lambda colours: crane if not colours else spilt if len(colours) == 1 and left > 1 else None
    t = np.array([[Player(W, s).play(a, plan_for(a))[0] for a in range(0, N_ANSWERS)] for s in range(2)])
    error = t.std() / t.size ** .5
    assert abs(t.mean() - exact[0]) < 4 * error, (t.mean(), exact[0], error)


def test_strings_fit_the_colours():
    """The made-up strings should be exactly those that fit: checked on the real words among them."""
    model, g = letter_model(W.ideal.codes), np.random.default_rng(0)
    M = data.np.asarray(W.M)
    for _ in range(30):
        answer, seen = g.integers(N_ANSWERS), []
        for guess in g.integers(0, len(WORDS), 2):
            seen.append((int(guess), int(M[guess, answer])))
        X, _ = strings(seen, model)
        made = {"".join(chr(97 + c) for c in x) for x in X}
        for i in range(N_ANSWERS):
            assert (WORDS[i] in made) == all(M[q, i] == p for q, p in seen), (WORDS[i], seen)


def test_habits():
    game = ["GBBYB", "GYBBB", "BYBBB", "GGBBB", "GGBBB", "GGGGG"]
    h = habits([(1, game)])
    assert h["dropped green"].tolist() == [0, 100, 0, 0]
    assert h["lost yellow"][2] == 0 and h["no progress"].tolist() == [0, 0, 0, 100]


def test_careful_player_keeps_greens():
    """Someone who forgets guesses but not greens should only ever drop one on purpose, to split a trap."""
    who = Player(W, 0, slip=1, green=0, yellow=1)
    who.splitters = lambda cand: None
    for a in range(0, N_ANSWERS, 10):
        t, rows = who.play(a, opener_only(IX["crane"]))
        green = set()
        for row in rows:
            assert all(row[i] == "G" for i in green), (WORDS[a], rows)
            green |= {i for i, c in enumerate(row) if c == "G"}
        assert (rows[-1] == decode(ALL_GREEN)) == (t != FAILED)


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok ", name)
