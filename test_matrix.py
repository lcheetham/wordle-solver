import random

from matrix import build_matrix
from wordle import decode, encode, feedback, load_words


def test_encode_roundtrip():
    for code in range(243):
        assert encode(decode(code)) == code
    assert encode("GGGGG") == 242 and encode("BBBBB") == 0


def test_matrix_matches_feedback():
    # Exhaustive on a random subset plus the known duplicate-letter traps:
    # the vectorised rule must agree with feedback() on every pair.
    words, _ = load_words()
    sample = random.Random(0).sample(words, 300)
    sample += ["speed", "abide", "shred", "eerie", "three", "erase", "llama", "hello"]
    M = build_matrix(sample, sample)
    for i, g in enumerate(sample):
        for j, a in enumerate(sample):
            assert M[i, j] == encode(feedback(g, a)), (g, a, decode(M[i, j]), feedback(g, a))


if __name__ == "__main__":
    test_encode_roundtrip()
    print("ok  test_encode_roundtrip")
    test_matrix_matches_feedback()
    print("ok  test_matrix_matches_feedback (308^2 pairs)")
