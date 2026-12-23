"""Play along with the real game: it suggests a guess, you type back the colours."""
import argparse
import json

import numpy as np

from learn import CostCurve
from solver import PRIORS, WORDS, LookaheadSolver, Solver
from wordle import ALL_GREEN, HERE, encode

INDEX = {w: i for i, w in enumerate(WORDS)}
OPENERS = {"soft": "salet"}               # best of six tried in full games; other settings choose their own
HELP = """Type the colours you got, g = green, y = yellow, b = grey (e.g. bygbb).
If you played a different word than suggested, type it first: crane bygbb
Commands: words (list likely answers), undo, new (restart), quit"""


def parse_colours(s):
    out = []
    for ch in s.lower():
        if ch == "g":
            out.append("G")
        elif ch == "y":
            out.append("Y")
        elif ch in "bx.-_":
            out.append("B")
        else:
            return None
    return encode("".join(out)) if len(out) == 5 else None


def load_curve(prior):
    path = HERE / "curves" / f"cost_{prior}_s0.json"
    if not path.exists():
        return None
    d = json.loads(path.read_text())
    return CostCurve(d["xs"], d["ys"])


class Session:
    def __init__(self, prior="soft", M=None):
        f = load_curve(prior)
        # End-game search needs the learned estimate for its shortlist.
        self.solver = LookaheadSolver(prior, M=M, f=f, opener=OPENERS.get(prior)) if f else Solver(prior, M=M)
        self.history, self.finished = [], None

    def candidates(self):
        return self.solver.candidates(tuple(self.history))

    def suggestion(self):
        return self.solver.next_guess(tuple(self.history))

    def enter(self, word, code):
        self.history.append((INDEX[word], code))

    def undo(self):
        if self.history:
            self.history.pop()
        elif self.finished:                 # that win was a typo: go back into the game
            self.history, self.finished = self.finished, None

    def possible(self, word):
        """Could `word` be the answer, given every colour typed so far?"""
        return all(self.solver.M[g, INDEX[word]] == p for g, p in self.history)

    def win(self):
        self.history, self.finished = [], self.history   # the solver keeps its memory, so the next game starts instantly

    def likely(self, n=10):
        cand = self.candidates()
        w = self.solver.w[cand]
        order = np.argsort(-w, kind="stable")[:n]
        return [(WORDS[cand[i]], w[i] / w.sum()) for i in order]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--prior", choices=PRIORS, default="soft")
    args = ap.parse_args(argv)

    print("loading...", flush=True)
    s = Session(args.prior)
    if s.solver.f is None:
        print(f"(no learned estimate for '{args.prior}' yet: using plain information scoring)")
    print(HELP)

    while True:
        cand = s.candidates()
        guess = None
        if len(cand) == 0:
            print("\nNo word fits those colours, probably a typo. Type 'undo'.")
        else:
            guess = WORDS[s.suggestion()]
            left = f"{len(cand)} possible words"
            if len(cand) <= 6:
                left = "could be: " + ", ".join(w for w, _ in s.likely(6))
            print(f"\nGuess {len(s.history) + 1}: {guess.upper()}   ({left})")

        try:
            line = input("> ").strip().lower()
        except EOFError:
            break
        parts = line.split()
        if not parts:
            continue
        if parts[0] in ("quit", "q", "exit"):
            break
        if parts[0] == "undo":
            s.undo()
            continue
        if parts[0] == "new":
            s.history, s.finished = [], None
            continue
        if parts[0] == "words":
            if not s.history:
                print("  Nothing ruled out yet, so every common word is about equally likely.")
                continue
            for w, p in s.likely():
                print(f"  {w}  {100 * p:.1f}%")
            continue

        word, colours = (guess, parts[0]) if len(parts) == 1 else (parts[0], parts[1])
        if word is None:
            print("Type the word you played too, e.g. 'crane bygbb', or 'undo'.")
            continue
        if word not in INDEX:
            print(f"'{word}' isn't in the word list.")
            continue
        code = parse_colours(colours)
        if code is None:
            print("Colours should be 5 letters of g / y / b, e.g. bygbb.")
            continue
        if code == ALL_GREEN:
            if not s.possible(word):
                print(f"{word.upper()} can't be the answer with the colours you typed before. Check them, or type 'undo'.")
                continue
            print(f"Solved in {len(s.history) + 1}. New game (type 'undo' if that was a typo, 'quit' to stop).")
            s.win()
            continue
        s.finished = None
        s.enter(word, code)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
