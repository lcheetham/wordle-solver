"""Pattern matrix: M[g, a] = encode(feedback(words[g], words[a])), as uint8."""
import hashlib
import os
import time

import numpy as np

from wordle import HERE, load_words

CACHE = HERE / "cache" / "patterns.npy"
KEY = HERE / "cache" / "patterns.key"      # which word list the table was built from
POW = 3 ** np.arange(4, -1, -1)  # [81, 27, 9, 3, 1]: same order as encode()


def to_codes(words):
    return np.array([[ord(c) - 97 for c in w.lower()] for w in words], dtype=np.int8)


def build_matrix(guesses, answers):
    """Vectorised over answers; loops over guesses only.

    Same rule as feedback(), restated so it doesn't need a running Counter:
    position i (letter c, not green) is yellow iff
        rank_i  <  avail
    where avail  = copies of c in the answer at non-green positions,
          rank_i = earlier non-green positions in the guess that are also c.
    The earlier copies take min(rank_i, avail) yellows between them, so there is
    one left for position i exactly when rank_i < avail.
    """
    G, A = to_codes(guesses), to_codes(answers)
    n = len(A)
    is_letter = np.stack([A == c for c in range(26)])  # (26, n, 5)
    out = np.empty((len(G), n), dtype=np.uint8)
    for gi, g in enumerate(G):
        green = A == g          # (n, 5)
        not_green = ~green
        code = np.zeros(n, dtype=np.int64)
        for i in range(5):
            c = g[i]
            avail = (is_letter[c] & not_green).sum(axis=1)
            rank = np.zeros(n, dtype=np.int64)
            for k in range(i):
                if g[k] == c:
                    rank += not_green[:, k]
            yellow = not_green[:, i] & (rank < avail)
            code += POW[i] * np.where(green[:, i], 2, yellow)
        out[gi] = code
    return out


def get_matrix():
    words, _ = load_words()
    key = hashlib.sha256(" ".join(words).encode()).hexdigest()
    if CACHE.exists() and KEY.exists() and KEY.read_text() == key:
        try:
            M = np.load(CACHE)
            if M.shape == (len(words), len(words)) and M.dtype == np.uint8:
                return M
        except (ValueError, OSError, EOFError):
            pass                                # damaged file: build it again
    t = time.time()
    print(f"building {len(words)}x{len(words)} pattern matrix...", flush=True)
    M = build_matrix(words, words)
    # Save under a temporary name and rename at the end, so stopping halfway
    # can't leave a half-written table behind.
    CACHE.parent.mkdir(exist_ok=True)
    tmp = CACHE.with_name(f"patterns.{os.getpid()}.tmp")
    try:
        with open(tmp, "wb") as f:
            np.save(f, M)
        KEY.unlink(missing_ok=True)
        os.replace(tmp, CACHE)
        KEY.write_text(key)
    except OSError as e:
        print(f"(couldn't save the table, so it will be rebuilt next time: {e})", flush=True)
    finally:
        tmp.unlink(missing_ok=True)
    print(f"done in {time.time() - t:.1f}s, cached to {CACHE.name}", flush=True)
    return M
