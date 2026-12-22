"""Fill template.html with the four measured stages -> docs/index.html, which GitHub Pages serves.

Run sheet_stages.py first, then this (python sheet_page/build.py).
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from matrix import get_matrix
from person import Person
from sheet_stages import SPLIT
from solver import N_ANSWERS, WORDS

FIRST = 30      # rules shown before "show the rest"
D = json.loads((HERE.parent / "cache" / "sheet_stages.json").read_text())
seen, opener = D.pop("seen"), D.pop("opener")
default = D["normal"]["default"]

# The trap example: a real position at level 1 (an answer that reaches it, and a word that splits it).
TRAPS = {("slate", "crimp"): ("drove", "dozen"), ("crane", "spilt"): ("haunt", "tough")}
REMARK = {"crane": "<p>Why CRANE? CRANE and SPILT are the best pair of common words to start with. SLATE does about as well if you learn "
                   "level 3 or 4, but it needs its own rules, so the ones here only work with CRANE.</p>\n"}
SMALL = "no one two three four five six seven".split()
M, ix = get_matrix(), {w: i for i, w in enumerate(WORDS)}
def left(cand, guess, answer):
    return cand[M[ix[guess], cand] == M[ix[guess], ix[answer]]]
answer, splitter = TRAPS[opener, default]
trap = left(left(np.arange(N_ANSWERS), opener, answer), default, answer)
person = Person(SPLIT, M)
worst = max(len(left(trap, splitter, WORDS[w])) for w in trap)
assert len(trap) > 4 and ix[splitter] in person.splitters(trap) and worst <= 3      # three guesses left after it
assert Person({}, M).value(trap, 3)[1] > 0 and sum(person.after(ix[splitter], trap, 3)[1:]) == 0


def nearest(x):
    return f"{int(round(x, -2 if x > 1000 else -1)):,}"


def word_set(d):
    groups = []
    for mask, word, cases in d["groups"]:
        inside = [i for i, g in enumerate(d["groups"]) if set(cases) < set(g[2])]
        parent = min(inside, key=lambda i: len(d["groups"][i][2]), default=None)
        groups.append([mask, word.upper(), len(cases), parent])
    return {"groups": groups, "singles": [[p, w.upper()] for p, w, _ in d["singles"]],
            "thirds": [[p, g.upper(), q, w.upper()] for p, g, q, w, *_ in d["thirds"]],
            "left": d["left"], "cover": round(100 * d["covered"] / N_ANSWERS), "first": f"{d['curve3'][FIRST]['mean']:.2f}",
            "stats": [[f"{s['mean']:.2f}", nearest(1 / s["lost"]) if s["lost"] else "0"] for s in d["stats"]]}


assert all(d["default"] == default for d in D.values())
sets = {name: word_set(d) for name, d in D.items()}
l1, l2 = (D["normal"]["stats"][i]["lost"] for i in (0, 1))
assert l2 < l1 and all(d["stats"][3]["lost"] == 0 for d in D.values())      # the page says level 4 never loses
words = {"OPENER": opener.upper(), "SECOND": default.upper(), "SPLITTER": splitter.upper(), "N_TRAP": SMALL[len(trap)], "REMARK": REMARK.get(opener, ""),
         "LEAVES": SMALL[worst], "SAFER": "much safer" if l1 > 2 * l2 else "about as safe"}
data = {"opener": opener.upper(), "second": default.upper(), "trap": [WORDS[i].upper() for i in trap], "sets": sets, "seen": seen, "show": FIRST,
        "every": round(1 / (D["normal"]["stats"][2]["mean"] - D["odd"]["stats"][2]["mean"]))}
html = (HERE / "template.html").read_text(encoding="utf-8")
for name, word in words.items():
    html = html.replace("{{" + name + "}}", word)
assert "{{" not in html
html = html.replace("/*DATA*/", json.dumps(data, separators=(",", ":")))
OUT = HERE.parent / "docs"
OUT.mkdir(exist_ok=True)
(OUT / "index.html").write_text(html, encoding="utf-8", newline="\n")
for name, s in sets.items():
    print(name, s["stats"], s["cover"], s["first"], len(s["singles"]), len(s["thirds"]), s["groups"])
print("every", data["every"], len(html))
