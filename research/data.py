"""The real-world data. Download three files into cache/research/ (links in README.md), then run

  python research/data.py

It keeps only what's needed. From the shared scores that's the puzzle number and the colours: no names or text.
"""
import csv
import io
import json
import os
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))                 # so every script here can use the solver's files
from solver import N_ANSWERS, WORDS  # noqa: E402

FOLDER = ROOT / "cache" / "research"
CORES = max(1, min(10, (os.cpu_count() or 2) - 2))
FILES = {"words": "English_Word_Prevalences.xlsx", "days": "2023_MCM_Problem_C_Data.zip", "grids": "tweets.csv.zip"}

# Answers missing from the word data: other forms and spellings borrow from a word that is there.
BORROW = dict(abled="able", began="begin", bused="bus", clued="clue", creme="cream", fewer="few",
              fibre="fiber", gayer="gay", gayly="gay", geese="goose", heard="hear", moult="molt",
              newer="new", nicer="nice", odder="odd", parer="pare", penne="pasta", plied="ply",
              rarer="rare", ruder="rude", safer="safe", saner="sane", shalt="shall", surer="sure",
              using="use", wider="wide", willy="silly", woken="wake", women="woman", billy="silly",
              dutch="french", welch="welsh", ramen="noodle", saute="fry", cyber="internet")
UNLISTED = (1.0, 2.5)                         # the rest: known by about 84% of people, rarely used
TYPOS = dict(rprobe="probe", clen="clean", marxh="marsh", tash="trash")
SQUARES = str.maketrans("🟩🟧🟨🟦⬛⬜", "GGYYBB", "\ufe0f")


def read_words(path):
    """[how widely known, how often used] for each answer. The first is a normal score: 0 means half of people know it."""
    import openpyxl
    rows = openpyxl.load_workbook(path, read_only=True)["Prevalence"].iter_rows(min_row=2, values_only=True)
    found = {str(r[0]).lower(): (r[3], r[4]) for r in rows if r[3] is not None and r[4] is not None}
    return [found.get(w) or found.get(BORROW.get(w)) or UNLISTED for w in WORDS[:N_ANSWERS]]


def read_days(path):
    """[puzzle number, answer, [% solved in 1, 2, ... 6, lost]]"""
    import openpyxl
    z = zipfile.ZipFile(path)
    sheet = openpyxl.load_workbook(io.BytesIO(z.read(z.namelist()[0])), read_only=True, data_only=True).worksheets[0]
    out = []
    for r in sheet.iter_rows(values_only=True):
        r = [x for x in r if x is not None]
        if len(r) < 12 or not isinstance(r[1], (int, float)):
            continue
        w = str(r[2]).strip().lower()
        w = "naive" if re.fullmatch("na.ve", w) else TYPOS.get(w, w)
        assert w in WORDS[:N_ANSWERS], w
        if abs(sum(r[5:12]) - 100) > 5:
            print(f"left out puzzle {r[1]} ({w}): its percentages add up to {sum(r[5:12])}")
            continue
        out.append([int(r[1]), w, list(r[5:12])])
    return out


def read_grids(path):
    """[puzzle number, colours of each guess] for every consistent, solved, shared score, one per person per puzzle."""
    csv.field_size_limit(10 ** 7)
    seen, out, dropped, z = set(), [], Counter(), zipfile.ZipFile(path)
    name = next(n for n in z.namelist() if n.endswith(".csv") and not n.startswith("__"))
    for r in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf8", newline="")):
        text = r["tweet_text"].translate(SQUARES)
        head = re.search(r"Wordle\s+(\d+)\s+([1-6X])/6", text)
        if not head or int(head[1]) != int(r["wordle_id"]):
            dropped["heading"] += 1
            continue
        rows = []
        for line in text[head.end():].splitlines():
            m = re.match(r"\s*([GYB]{5})", line)
            if m:
                rows.append(m[1])
            elif rows:
                break
        if head[2] == "X" or len(rows) != int(head[2]) or rows[-1] != "GGGGG" or "GGGGG" in rows[:-1]:
            dropped["squares"] += 1
        elif (r["tweet_username"], head[1]) in seen:
            dropped["repeat"] += 1
        else:
            seen.add((r["tweet_username"], head[1]))
            out.append([int(head[1]), rows])
    print("shared scores dropped:", dict(dropped))
    return out


def load(name):
    path = FOLDER / f"{name}.json"
    if not path.exists():
        raise SystemExit(f"{path.relative_to(ROOT)} is missing. See research/README.md for what to download, then run python research/data.py")
    return json.loads(path.read_text())


def words():
    return np.array(load("words"), float).T


def days():
    """(puzzle numbers, answers, share solved in 1, 2, ... 6 and lost)"""
    d = load("days")
    x = np.array([r[2] for r in d], float)
    return np.array([r[0] for r in d]), [r[1] for r in d], x / x.sum(1, keepdims=True)


def grids():
    return load("grids")


if __name__ == "__main__":
    FOLDER.mkdir(parents=True, exist_ok=True)
    for name, file in FILES.items():
        if (FOLDER / file).exists():
            out = globals()[f"read_{name}"](FOLDER / file)
            (FOLDER / f"{name}.json").write_text(json.dumps(out))
            print(f"{name}: {len(out)} rows")
        else:
            print(f"{name}: {file} isn't in {FOLDER.relative_to(ROOT)} yet")
    if (FOLDER / FILES["grids"]).exists():
        print("You can delete tweets.csv.zip now. It has people's usernames in it, and nothing here needs it again.")
