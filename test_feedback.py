from collections import Counter

from wordle import feedback, filter_candidates

CASES = [
    # guess,  answer,  expected
    ("SPEED", "ABIDE", "BBYBY"),  # one E in answer: first E yellow, second grey
    ("SPEED", "SHRED", "GBBGG"),  # the green E must not be stolen by the earlier E
    ("EERIE", "THREE", "YBGBG"),  # three guessed, two in answer, one green
    ("ERASE", "SPEED", "YBBYY"),  # two E's in each, neither green: both yellow
    ("CRANE", "CRANE", "GGGGG"),
    ("CRANE", "BUILT", "BBBBB"),
]


def single_pass(guess, answer):
    """The tempting buggy version: Counter of the whole answer, one pass."""
    unused = Counter(answer)
    out = []
    for g, a in zip(guess, answer):
        if g == a:
            out.append("G")
            unused[g] -= 1
        elif unused[g] > 0:
            out.append("Y")
            unused[g] -= 1
        else:
            out.append("B")
    return "".join(out)


def test_cases():
    for guess, answer, expected in CASES:
        got = feedback(guess, answer)
        assert got == expected, f"{guess}/{answer}: got {got}, want {expected}"


def test_cases_catch_the_single_pass_bug():
    # A test suite that the buggy version also passes isn't testing anything.
    assert any(single_pass(g, a) != e for g, a, e in CASES)


def test_filter_keeps_answer():
    words = ["SHRED", "SPEED", "ABIDE", "CRANE"]
    assert "SHRED" in filter_candidates(words, "SPEED", feedback("SPEED", "SHRED"))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok ", name)
    print("single_pass on SPEED/SHRED gives", single_pass("SPEED", "SHRED"))
