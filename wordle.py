from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
GREEN, YELLOW, GREY = "G", "Y", "B"
DIGIT = {GREY: 0, YELLOW: 1, GREEN: 2}
ALL_GREEN = 242  # encode("GGGGG")


def feedback(guess: str, answer: str) -> str:
    """Colour pattern for `guess` against `answer`, e.g. 'BBYBY'.

    Pass 1 (folded into the Counter): greens are fixed first, and the
    answer letters they use are never offered to yellows.
    Pass 2: left to right, a non-green letter is yellow only while an
    unused copy remains in the answer.
    """
    unused = Counter(a for g, a in zip(guess, answer) if g != a)
    out = []
    for g, a in zip(guess, answer):
        if g == a:
            out.append(GREEN)
        elif unused[g] > 0:
            out.append(YELLOW)
            unused[g] -= 1
        else:
            out.append(GREY)
    return "".join(out)


def filter_candidates(candidates, guess, observed):
    return [w for w in candidates if feedback(guess, w) == observed]


def encode(pattern: str) -> int:
    """'GYBBG' -> base-3 integer in 0..242, first letter most significant."""
    code = 0
    for ch in pattern:
        code = code * 3 + DIGIT[ch]
    return code


def decode(code: int) -> str:
    chars = []
    for _ in range(5):
        code, d = divmod(code, 3)
        chars.append("BYG"[d])
    return "".join(reversed(chars))


def load_words():
    """All words (original answers first, then allowed-only) and the answer count."""
    answers = (HERE / "words" / "answers.txt").read_text().split()
    allowed = (HERE / "words" / "allowed.txt").read_text().split()
    return answers + allowed, len(answers)
