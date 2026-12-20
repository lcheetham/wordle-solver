"""Play every original answer (plus some off-list words) under each prior."""
import random
import time
from collections import Counter

from matrix import get_matrix
from solver import N_ANSWERS, PRIORS, WORDS, Solver


def summarise(results):
    solved = [r for r in results if r is not None]
    dist = Counter(solved)
    hist = "  ".join(f"{t}:{dist.get(t, 0)}" for t in range(1, 7))
    over = sum(r > 6 for r in solved)
    stuck = len(results) - len(solved)
    mean = sum(solved) / len(solved) if solved else float("nan")
    return f"mean {mean:.3f}   {hist}   >6:{over}   stuck:{stuck}"


def eval_sets():
    """All 2,315 original answers, and VROOM plus 199 random allowed-only words."""
    rng = random.Random(0)
    off_list = [WORDS.index("vroom")] + rng.sample(range(N_ANSWERS, len(WORDS)), 199)
    return list(range(N_ANSWERS)), off_list


def main():
    M = get_matrix()
    real, off_list = eval_sets()

    for prior in PRIORS:
        t = time.time()
        s = Solver(prior, M=M)
        opener = WORDS[s.next_guess()]
        t_open = time.time() - t
        r_real = [s.play(a) for a in real]
        r_off = [s.play(a) for a in off_list]
        print(f"\n== {prior}  (opener {opener.upper()}, {t_open:.1f}s; total {time.time() - t:.1f}s)")
        print(f"  2,315 real answers: {summarise(r_real)}")
        print(f"  200 off-list words: {summarise(r_off)}   [VROOM: {r_off[0]}]")


if __name__ == "__main__":
    main()
