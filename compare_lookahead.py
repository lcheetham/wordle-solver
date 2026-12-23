"""Soft setting: one-step solver, then with end-game search, then also opening with SALET as play.py does. Same learned f."""
import time

from matrix import get_matrix
from play import load_curve
from simulate import eval_sets, summarise
from solver import LookaheadSolver, Solver

M = get_matrix()
f = load_curve("soft")
real, off_list = eval_sets()
for name, s in [("one-step", Solver("soft", M=M, f=f)),
                ("lookahead", LookaheadSolver("soft", M=M, f=f)),
                ("lookahead, SALET first", LookaheadSolver("soft", M=M, f=f, opener="salet"))]:
    t = time.time()
    r_real = [s.play(a) for a in real]
    r_off = [s.play(a) for a in off_list]
    print(f"\n== {name}  ({time.time() - t:.0f}s)", flush=True)
    print(f"  real     {summarise(r_real)}", flush=True)
    print(f"  off-list {summarise(r_off)}   [VROOM: {r_off[0]}]", flush=True)
