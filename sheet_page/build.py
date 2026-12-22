"""Fill template.html with the four measured stages -> docs/index.html, which GitHub Pages serves.

Run sheet.py, then sheet_stages.py, then this (python sheet_page/build.py).
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from matrix import get_matrix
from solver import N_ANSWERS, WORDS

FIRST = 30      # rules shown before "show the rest"
D = json.loads((HERE.parent / "cache" / "sheet_stages.json").read_text())
seen = list(json.loads((HERE.parent / "cache" / "sheets.json").read_text())["counts"])

# The trap example is a real position at level 1, and BLIMP does what the page says.
M, ix = get_matrix(), {w: i for i, w in enumerate(WORDS)}
def left(cand, guess, answer):
    return cand[M[ix[guess], cand] == M[ix[guess], ix[answer]]]
trap = left(left(np.arange(N_ANSWERS), "raise", "match"), "cloth", "match")
assert [WORDS[i] for i in trap] == ["batch", "hatch", "match", "patch", "watch"]
assert [WORDS[i] for i in left(trap, "blimp", "hatch")] == ["hatch", "watch"]
assert all(len(left(trap, "blimp", w)) == 1 for w in ("batch", "match", "patch"))


def nearest(x):
    return f"{int(round(x, -2 if x > 1000 else -1)):,}"


def word_set(d):
    groups = []
    for mask, word, cases, _ in d["groups"]:
        inside = [i for i, g in enumerate(d["groups"]) if set(cases) < set(g[2])]
        parent = min(inside, key=lambda i: len(d["groups"][i][2]), default=None)
        groups.append([mask, word.upper(), len(cases), parent])
    return {"groups": groups, "singles": [[p, w.upper()] for p, w in d["singles"]],
            "thirds": [[p, g.upper(), q, w.upper()] for p, g, q, w, *_ in d["thirds"]],
            "left": d["left"], "cover": round(100 * d["covered"] / N_ANSWERS), "first": f"{d['curve3'][FIRST]:.2f}",
            "stats": [[f"{s['mean']:.2f}", nearest(1 / s["lost"])] for s in d["stats"]]}


sets = {name: word_set(d) for name, d in D.items()}
data = {"sets": sets, "seen": seen, "show": FIRST,
        "every": round(1 / (D["normal"]["stats"][2]["mean"] - D["odd"]["stats"][2]["mean"]))}
html = (HERE / "template.html").read_text(encoding="utf-8").replace("/*DATA*/", json.dumps(data, separators=(",", ":")))
OUT = HERE.parent / "docs"
OUT.mkdir(exist_ok=True)
(OUT / "index.html").write_text(html, encoding="utf-8", newline="\n")
for name, s in sets.items():
    print(name, s["stats"], s["cover"], s["first"], len(s["singles"]), len(s["thirds"]), s["groups"])
print("every", data["every"], len(html))
