# Wordle solver

A Wordle solver that plays along with the real game. It suggests a guess, you type back the colours you got, and it suggests the next one. On the original answer list it averages about 3.47 guesses and has never needed more than 6.

**[Open the cheat sheet](https://lcheetham.github.io/wordle-solver/)**: the solver's advice boiled down to rules a person can learn, in four levels. It runs in your browser, with nothing to install.

## How to play

You need Python 3.10+ and numpy.

```
pip install -r requirements.txt
python play.py
```

The first run takes about 15 seconds to build a lookup table (saved in `cache/`, about 170 MB). After that it starts in a few seconds.

Each turn it shows a guess. Play that word in Wordle, then type the colours you got: `g` for green, `y` for yellow, `b` for grey. For example, `bygbb`. If you played a different word, type the word first: `crane bygbb`.

Other commands: `words` lists the most likely answers, `undo` takes back your last entry, `new` starts a new game, `quit` exits. A new game starts automatically after you solve one.

If no word fits what you typed, it tells you. That's almost always a typo, so `undo` and re-enter it.

## How it works

**Colours.** `feedback()` works out the colours for a guess against an answer. Repeated letters are the tricky part. Greens are settled first, and then yellows are handed out left to right, only while the answer still has unused copies of that letter. So SPEED against SHRED gives 🟩⬛⬛🟩🟩, not 🟩⬛🟨🟩🟩.

**Lookup table.** Every guess is checked against every possible answer once, in advance: 12,972 × 12,972 colour patterns, vectorised with numpy. After that, "which words are still possible?" and "how does this guess split them?" are just table lookups.

**Which words could be the answer?** There are three settings:

- `uniform`: all 12,972 accepted words are equally likely.
- `answers`: only the 2,315 words from the original answer list. It plays strongest, but it breaks if the real answer is a word NYT added later (VROOM, for example).
- `soft` (default): original answers are likely, and every other word is unlikely but still possible. This is closest to the real game.

Internally each setting is just a weight per word, so all three share one code path.

**Choosing a guess.** A guess splits the remaining words into groups by the colours it would produce. The solver picks the guess with the lowest expected number of guesses to finish.

"Guesses still needed" is learned from the solver's own games. Every position it reaches gives one data point: (how uncertain the position was, measured as entropy, and how many guesses it actually took from there). A curve is fitted to those points and then refitted a few times as the solver improves. The curve is fitted on half the answers and checked on the other half, so it isn't memorising them.

This beats the usual "maximise information" approach whenever some words are much likelier than others, as they are in the soft setting. Near the end of a game, information-maximising won't simply guess a word that's 95% likely, because a different guess would teach it more. Expected guesses gets that right.

**End-game search.** Once 50 or fewer words remain, the solver stops trusting the average estimate. It plays out the rest of the game exactly: for each of its best few guesses, it tries every possible colour result and recurses to the end. A loss (more than 6 guesses) counts as 10 extra guesses, so it takes the safe route whenever there's a real chance of losing. This is what deals with traps like fight / might / night / tight / wight, where it guesses something like TAMIN to test several first letters at once.

## Results

Average number of guesses over all 2,315 original answers:

| Setting | Maximise information | Expected guesses (learned estimate) |
|---|---|---|
| uniform | 3.97 | 3.97 |
| answers | 3.46 | 3.43 |
| soft | 3.74 | 3.44–3.47 (run-to-run variation) |

For reference, the best possible average on the original answer list is about 3.42, found by exhaustive search.

Soft setting, with and without the end-game search:

| | Average (real answers) | 6-guess games (real) | Losses on 200 off-list words |
|---|---|---|---|
| Expected guesses only | 3.469 | 7 | 8 |
| + end-game search | 3.469 | 4 | 4 |

Some things the experiments showed:

- **Treating every word as equally likely costs about half a guess per game.** Uniform scores about 3.97 against about 3.47 for soft.
- **Learning "guesses still needed" helps most when the settings make some words much likelier than others.** Soft improved by 0.3 guesses. Uniform didn't change, because when every word is equally likely, "most information" and "fewest expected guesses" mostly agree.
- **A tie-breaking bug is worth knowing about.** At first, exact ties went to the word earlier in the list, and the original answers come first. That quietly gave the uniform setting a hint worth about 0.12 guesses. Ties are now broken at random.
- **Run-to-run noise is about ±0.02**, so smaller differences in these tables (including the "best opener" debates) don't mean much.

## The cheat sheet

[Wordle by levels](https://lcheetham.github.io/wordle-solver/) turns the solver into rules you can memorise, organised like a Rubik's cube method. You always open with RAISE.

| Level | What you learn | New rules | Average | Games lost |
|---|---|---|---|---|
| 1: Beginner's | Always CLOTH second, and how to spot a trap | 0 | 3.79 | 1 in 450 |
| 2: 2-look | Second words that depend on only some of the tiles | 10 | 3.72 | 1 in 310 |
| 3: Exact | The best second word for every colour result | 124 | 3.59 | 1 in 500 |
| 4: Third word | A third word wherever 3 or more common words still fit | 161 | 3.50 | 1 in 7,700 |

These are for a simulated person finishing the game, not the solver: they know every common word that fits, pick one at random, and always spot the trap. Each of the 2,315 original answers is played 100 times. The table uses normal words only. The page can also switch to any accepted word, which is slightly faster but loses more often at level 4 (3.47, 1 in 2,100).

More second words make you faster but barely change how often you lose. Knowing the third word is what nearly gets rid of losing.

To rebuild the page, run `python sheet.py --quick`, `python sheet_stages.py` and `python sheet_page/build.py`, in that order.

## Files

| File | What it does |
|---|---|
| `play.py` | Interactive play mode |
| `wordle.py` | Colour feedback, pattern encoding, word list loading |
| `matrix.py` | Builds and caches the guess × answer pattern table |
| `solver.py` | Settings, scoring, the solver and the end-game search |
| `learn.py` | Learns the "guesses still needed" curve (`python learn.py --prior soft`, about 10 minutes) |
| `simulate.py` | Plays every answer under each setting |
| `compare_lookahead.py` | With vs without the end-game search |
| `docs/index.html` | The cheat sheet page |
| `sheet.py`, `sheet_stages.py` | Find and measure the cheat sheet's rules |
| `sheet_careful.py` | The simulated person who finishes the games |
| `sheet_levels.py`, `sheet_curve.py`, `sheet_groups.py` | Experiments on how to split the rules into levels, reused by `sheet_stages.py` |
| `sheet_page/` | Page template and build script |
| `test_feedback.py`, `test_matrix.py` | Tests, including the repeated-letter cases |
| `curves/` | Learned curves, so `play.py` works straight away |
| `words/` | Word lists |
| `requirements.txt` | Python dependencies |
| `LICENSE` | MIT licence |

## Credits

- Word lists are from cfreshman's public GitHub gists, taken from the original Wordle source: [answers](https://gist.github.com/cfreshman/a03ef2cba789d8cf00c08f767e0fad7b) (2,315) and [other allowed guesses](https://gist.github.com/cfreshman/cdcdf777450c5b5301e439061d29694c) (10,657). NYT has changed the lists a little since, so they don't exactly match today's game.
- Code written with [Claude Code](https://claude.com/claude-code) (Claude Opus 5.5). I directed the design and experiments.
- Not affiliated with The New York Times. Wordle is a trademark of The New York Times Company.

## Licence

MIT, see [LICENSE](LICENSE). The word lists are third-party data and are included only for convenience.
