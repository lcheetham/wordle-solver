"""play.py: impossible wins, undoing a win, and recovering from a damaged table."""
import builtins
import contextlib
import io
import tempfile
from pathlib import Path

import numpy as np

import matrix
import play


def run(*lines):
    todo, out = list(lines), io.StringIO()

    def fake_input(prompt=""):
        if not todo:
            raise EOFError
        return todo.pop(0)

    real, builtins.input = builtins.input, fake_input
    try:
        with contextlib.redirect_stdout(out):
            play.main([])
    finally:
        builtins.input = real
    return out.getvalue()


def test_impossible_win_is_refused():
    out = run("raise bbbbb", "raise ggggg")
    assert "RAISE can't be the answer" in out and "Solved" not in out


def test_win_can_be_undone():
    out = run("raise bbbbb", "mulch ggggg", "undo")
    assert "Solved in 2" in out and out.rstrip().splitlines()[-1].startswith("Guess 2:")


def test_undo_after_new_game_starts_does_nothing_odd():
    out = run("raise bbbbb", "mulch ggggg", "raise bbbbb", "undo", "undo")
    assert out.rstrip().splitlines()[-1].startswith("Guess 1:")


def test_opens_with_salet():
    assert "Guess 1: SALET" in run()


def test_words_before_any_guess():
    assert "0.0%" not in run("words")


def test_damaged_or_outdated_table_is_rebuilt():
    words = "crane slate raise light fight".split()
    old = matrix.CACHE, matrix.KEY, matrix.load_words
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
        matrix.CACHE, matrix.KEY = Path(d) / "patterns.npy", Path(d) / "patterns.key"
        matrix.load_words = lambda: (words, 5)
        try:
            good = matrix.get_matrix()
            matrix.CACHE.write_bytes(matrix.CACHE.read_bytes()[:140])          # half-written file
            assert (matrix.get_matrix() == good).all()
            matrix.CACHE.write_bytes(b"")                                       # empty file
            assert (matrix.get_matrix() == good).all()
            words[0], words[1] = words[1], words[0]                             # same length, different list
            assert (matrix.get_matrix() == matrix.build_matrix(words, words)).all()
            assert not list(Path(d).glob("*.tmp"))
        finally:
            matrix.CACHE, matrix.KEY, matrix.load_words = old


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok ", name)
