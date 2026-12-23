# Wordle solver

A Wordle solver that plays along with the real game. It suggests a guess, you type back the colours you got, and it suggests the next one. On the original answer list it averages about 3.43 guesses and has never needed more than 6.

**[Open the cheat sheet](https://lcheetham.github.io/wordle-solver/)**: the solver's advice boiled down to rules a person can learn, in four levels. It runs in your browser, with nothing to install.

## How to play

You need [Python](https://www.python.org/downloads/) 3.10 or newer. Download the code with the green **Code** button at the top of this page (choose "Download ZIP" and unzip it), or with `git clone https://github.com/lcheetham/wordle-solver`. Then open a terminal in that folder and run:

```
pip install -r requirements.txt
python play.py
```

The first run takes about 15 seconds to build a lookup table (saved in `cache/`, about 170 MB). After that it starts in a few seconds.

Each turn it shows a guess. Play that word in Wordle, then type the colours you got: `g` for green, `y` for yellow, `b` for grey. For example, `bygbb`. If you played a different word, type the word first: `crane bygbb`.

Other commands: `words` lists the most likely answers, `undo` takes back your last entry (including a win you typed by mistake), `new` starts a new game, `quit` exits. A new game starts automatically after you solve one.

If no word fits what you typed, it tells you. That's almost always a typo, so `undo` and re-enter it.

## How it works

**Colours.** `feedback()` works out the colours for a guess against an answer. Repeated letters are the tricky part. Greens are settled first, and then yellows are handed out left to right, only while the answer still has unused copies of that letter. So SPEED against SHRED gives 🟩⬛⬛🟩🟩, not 🟩⬛🟨🟩🟩.

**Lookup table.** Every guess is checked against every possible answer once, in advance: 12,972 × 12,972 colour patterns, vectorised with numpy. After that, "which words are still possible?" and "how does this guess split them?" are just table lookups.

**Which words could be the answer?** There are three settings:

- `uniform`: all 12,972 accepted words are equally likely.
- `answers`: only the 2,315 words from the original answer list. It plays strongest, but it breaks if the real answer is a word NYT added later (VROOM, for example).
- `soft` (default): original answers are likely, and every other word is unlikely but still possible. This is closest to the real game.

To choose one, run for example `python play.py --prior uniform`. The `answers` setting needs its estimate learned first (`python learn.py --prior answers`, a few minutes). Without it, it falls back to a simpler scoring method.

Internally each setting is just a weight per word, so all three share one code path.

**Choosing a guess.** A guess splits the remaining words into groups by the colours it would produce. The solver picks the guess with the lowest expected number of guesses to finish.

"Guesses still needed" is learned from the solver's own games. Every position it reaches gives one data point: (how uncertain the position was, measured as entropy, and how many guesses it actually took from there). A curve is fitted to those points and then refitted a few times as the solver improves. The curve is fitted on half the answers and checked on the other half, so it isn't memorising them.

This beats the usual "maximise information" approach whenever some words are much likelier than others, as they are in the soft setting. Near the end of a game, information-maximising won't simply guess a word that's 95% likely, because a different guess would teach it more. Expected guesses gets that right.

**First word.** It always opens with SALET. The expected-guesses score only looks one guess ahead and would pick RAISE, but SALET did best of the six openers tried in full games (see [Results](#results)). The other two settings still choose their own opener.

**End-game search.** Once 50 or fewer words remain, the solver stops trusting the average estimate. It plays out the rest of the game exactly: for each of its best few guesses, it tries every possible colour result and recurses to the end. A loss (more than 6 guesses) counts as 10 extra guesses, so it takes the safe route whenever there's a real chance of losing. This is what deals with traps like fight / might / night / tight / wight, where it guesses something like TAMIN to test several first letters at once.

## Results

Average number of guesses over all 2,315 original answers:

| Setting | Maximise information | Expected guesses (learned estimate) |
|---|---|---|
| uniform | 3.97 | 3.97 |
| answers | 3.46 | 3.43 |
| soft | 3.74 | 3.44–3.47 (run-to-run variation) |

For reference, the best possible average on the original answer list is about 3.42, found by exhaustive search.

Soft setting, adding the end-game search and then the SALET opener:

| | Average (real answers) | 6-guess games (real) | Losses on 200 off-list words |
|---|---|---|---|
| Expected guesses only | 3.469 | 7 | 8 |
| + end-game search | 3.469 | 4 | 4 |
| + always opening with SALET | 3.429 | 2 | 2 |

Other openers, with the end-game search: SLATE and CRATE 3.433, TRACE 3.435, CRANE 3.445, RAISE 3.469. The top four are too close to separate. SALET is also the best opener under [perfect play](https://pubsonline.informs.org/doi/10.1287/opre.2022.0434).

Some things the experiments showed:

- **Treating every word as equally likely costs about half a guess per game.** Uniform scores about 3.97 against about 3.47 for soft.
- **Learning "guesses still needed" helps most when the settings make some words much likelier than others.** Soft improved by 0.3 guesses. Uniform didn't change, because when every word is equally likely, "most information" and "fewest expected guesses" mostly agree.
- **A tie-breaking bug is worth knowing about.** At first, exact ties went to the word earlier in the list, and the original answers come first. That quietly gave the uniform setting a hint worth about 0.12 guesses. Ties are now broken at random.
- **Run-to-run noise is about ±0.02**, so smaller differences in these tables (including the "best opener" debates) don't mean much.

## The cheat sheet

[Wordle by levels](https://lcheetham.github.io/wordle-solver/) turns the solver into rules you can memorise, organised like a Rubik's cube method. You always open with CRANE.

| Level | What you learn | New rules | Average | Games lost |
|---|---|---|---|---|
| 1: Beginner's | Always SPILT second, and how to spot a trap | 0 | 3.71 | 1 in 870 |
| 2: 2-look | Second words that depend on only some of the tiles | 10 | 3.63 | 1 in 1,100 |
| 3: Exact | The best second word for every colour result | 121 | 3.53 | 1 in 3,400 |
| 4: Third word | A third word wherever it helps and 3 or more common words still fit | 130 | 3.46 | 0 |

This is for normal words only. The page can also switch to any accepted word, which is slightly faster (3.50 at level 3, 3.43 at level 4).

**How much is each rule worth?** Two words get you roughly half of what the whole sheet can give you, and the other 261 rules get you the rest. [The write-up](writeup/README.md) (also as a [paper](writeup/paper.pdf)) explains how we measured that, including with a simulated player who makes mistakes like real people do.

### Who are the words chosen for?

**A word is judged by who has to finish the game.** In `play.py` the solver picks every guess to the end, so it plays whatever is best for the solver. That's why the two open with different words: SALET for the solver, CRANE for the sheet. With the cheat sheet you're on your own once the memorised words run out, so its words are chosen by how well a person does after them.

These can be different words. Say you open with RAISE. If it gives a yellow R and a yellow E and the rest grey, DETER is a fine second word for the solver, which never loses from there. But it can leave 26 words that all end in ER, which is hard for a person to get out of.

The "person" is simulated (`person.py`), with fixed habits and no lookahead:

1. They play the words from their level of the sheet.
2. If the words that still fit are nearly the same, they don't guess one of them. They play a common word containing as many as possible of the letters that differ. This happens when 3 or more words share at least 3 letters in the same places, or 6 or more share at least 2. They never do it on guess 6.
3. Otherwise they play a random common word that fits.

Each word is scored by average guesses, with a loss counting as 10 extra guesses, the same as in `play.py`. The scores are exact averages over every random choice, not samples. `test_person.py` checks them against a separate simulation.

This is an assumption about how people play, not something measured from real games. The person is too good in one way: they know all 2,315 original answers and never misread a colour. They're too weak in another: a real player chooses more sensibly than at random. "0 games lost" at level 4 means that this person never loses on any of the 2,315 original answers. It isn't a promise about words NYT has added since.

### Why CRANE?

The solver's quick score, which looks one guess ahead, puts RAISE first out of all 12,972 words. Playing full games says otherwise: with the original answer list, the solver averages 3.47 after RAISE, 3.44 after CRANE and 3.43 after SLATE, CRATE, TRACE or SALET.

For the sheet, all 2,315 original answers were tried as the opener. Each was given an estimated score two guesses deep, based on how the simulated person does from positions of each size. About a hundred were then scored exactly at level 3, and all four levels were built for the closest rivals (normal words, average guesses):

| Opener | Level 1 | Level 2 | Level 3 | Level 4 |
|---|---|---|---|---|
| CRANE | 3.708 | 3.628 | 3.527 | 3.458 |
| SLATE | 3.773 | 3.660 | 3.522 | 3.457 |
| CRATE | 3.762 | 3.659 | 3.523 | 3.460 |
| TRACE | 3.768 | 3.659 | 3.526 | 3.462 |
| SLANT | 3.715 | 3.630 | 3.533 | 3.464 |
| RAISE | 3.788 | 3.698 | 3.571 | 3.498 |

CRANE is the quickest at levels 1 and 2, where most people will stay. A search of all pairs of common words also found nothing better than CRANE and SPILT for level 1. David Rusin [found the same pair](https://web.ma.utexas.edu/users/rusin/wordle/) first, by April 2023, for a player who then guesses any word that fits. SLATE is ahead at levels 3 and 4, but by 0.005 of a guess or less, and it's safer at level 2 (it loses 1 game in 6,800). `python sheet_stages.py slate` builds that version.

If you only want to memorise one word, SLATE is the better choice: on its own it averages 3.80 for the simulated person, against 3.84 for CRANE. CRANE is only ahead once SPILT follows it.

The words come from shortlists drawn up with the solver's estimate, so a slightly better word could have been missed.

### Rebuilding it

Run `python sheet_stages.py` and then `python sheet_page/build.py`. It takes about a minute.

## Files

| File | What it does |
|---|---|
| `play.py` | Interactive play mode |
| `wordle.py` | Colour feedback, pattern encoding, word list loading |
| `matrix.py` | Builds and caches the guess × answer pattern table |
| `solver.py` | Settings, scoring, the solver and the end-game search |
| `learn.py` | Learns the "guesses still needed" curve (`python learn.py --prior soft`, about 10 minutes) |
| `simulate.py` | Plays every answer under each setting |
| `compare_lookahead.py` | With and without the end-game search and the SALET opener |
| `docs/index.html` | The cheat sheet page |
| `sheet_stages.py` | Chooses and scores the words for each level |
| `person.py` | The simulated strong player who finishes the games on the cheat sheet |
| `sheet_page/` | Page template and build script |
| `writeup/` | How much memorising helps: a short write-up and the full paper |
| `research/` | The code behind the write-up, and how to check it |
| `test_*.py` | Tests: repeated letters, the pattern table, play mode, and the cheat sheet's scores |
| `curves/` | Learned curves, so `play.py` works straight away |
| `words/` | Word lists |
| `requirements.txt` | Python dependencies |
| `LICENSE` | MIT licence |

## Credits

- Word lists are from cfreshman's public GitHub gists, taken from the original Wordle source: [answers](https://gist.github.com/cfreshman/a03ef2cba789d8cf00c08f767e0fad7b) (2,315) and [other allowed guesses](https://gist.github.com/cfreshman/cdcdf777450c5b5301e439061d29694c) (10,657). NYT has changed the lists a little since, so they don't exactly match today's game.
- David Rusin's [Wordle strategies for people](https://web.ma.utexas.edu/users/rusin/wordle/) (University of Texas at Austin) got to CRANE + SPILT before this project did, and includes about 30 extra rules for never losing with it. This project reached the pair separately and found that page afterwards.
- Code written with [Claude Code](https://claude.com/claude-code) (Claude Opus 5.5). I directed the design and experiments.
- Not affiliated with The New York Times. Wordle is a trademark of The New York Times Company.

## Licence

MIT, see [LICENSE](LICENSE). The word lists are third-party data and are included only for convenience.
