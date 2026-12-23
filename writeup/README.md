# How much does memorising Wordle words help?

*By Lawrence Cheetham, made with Claude (Anthropic). I led with the questions and ideas. Claude wrote the code, ran the experiments and drafted this write-up.*

There's also a [paper version (PDF)](paper.pdf) with the full method. It hasn't been peer reviewed.

**Short answer:** two words get you roughly half of what our full cheat sheet can give you. Getting the other half takes 261 more rules.

The two words are CRANE and SPILT, played first and second in every game, whatever the colours say.

## The question

A Rubik's cube can be solved with a handful of memorised moves, or faster with hundreds. Wordle can work the same way. Our [cheat sheet](https://lcheetham.github.io/wordle-solver/) starts with two fixed words, then adds rules such as "if CRANE gives you these colours, play this next".

The sheet has 261 of those rules, and nobody wants to learn 261 rules without knowing what they're worth. So we asked: **how much better do you get for each extra thing you memorise?**

## How we measured it

We simulated people playing Wordle. A simulated person plays the words they've memorised, then finishes the game alone. We gave them nothing to start with, then CRANE, then SPILT, then the rules one at a time, most useful first. Each time, we worked out their average number of guesses over the 2,315 words on the original answer list.

We used two kinds of player:

- **The strong player** knows every answer and never misreads a colour. When several words are nearly the same, like LIGHT, FIGHT and MIGHT, they spot the trap and play a word that tells them apart. Otherwise they guess any word that fits.
- **The realistic player** forgets words, overlooks clues and sometimes gets stuck, about as often as real people do. More on that below.

## What we found

![Average guesses fall steeply over the first two memorised words, then slowly over the next 261 rules, for both players](curve.png)

| Memorised so far | Strong player's average | Share of the benefit | Realistic player's average | Share of the benefit |
|---|---|---|---|---|
| Nothing | 4.05 | 0% | 4.39 | 0% |
| CRANE | 3.84 | 35% | 4.17 | 35% |
| + SPILT | 3.71 | 58% | 4.05 | 54% |
| + 10 rules | 3.63 | 71% | 3.97 | 68% |
| + 50 rules | 3.55 | 84% | 3.90 | 79% |
| + 100 rules | 3.51 | 91% | 3.85 | 88% |
| + all 261 rules | 3.46 | 100% | 3.77 | 100% |

"Share of the benefit" means how far you've got from knowing nothing to knowing the whole sheet. The realistic player improves by 0.62 of a guess in total, and 0.34 of that comes from the first two words.

The whole sheet isn't the most anyone could memorise, but it's close. Perfect play averages [3.42](https://pubsonline.informs.org/doi/10.1287/opre.2022.0434), and the sheet takes the strong player 94% of the way there. Measured against perfect play, the first two words get them 54% of the way, not 58%.

The two players are far apart in skill, but their curves have nearly the same shape. If you want to learn a little, learn two words. If you want a bit more, the first 10 rules are the best value on the sheet. After that, each rule helps less and less.

**If you only want one word, make it SLATE.** On its own it beats CRANE by 0.04 of a guess for the strong player. CRANE only wins once SPILT follows it.

## Making the player realistic

The strong player isn't much like a person, so the result might only have been true for someone who plays that well. To check, we needed a player who goes wrong the way people do.

We did that by **matching**: changing how forgetful and careless the player is until their results look like real people's results. We compared two things.

**Scores.** We used the share of people who solved each day's puzzle in 2, 3, 4, 5 or 6 guesses in 2022. We adjusted the player using the odd-numbered puzzles, and kept the even-numbered ones back as a test.

**Habits.** We used 233,902 of the coloured-square grids people shared in early 2022. The squares don't show the words, but they do show some mistakes. If someone finds a green and their next guess has no green there, they've dropped it.

| How often a found green is dropped | Guess 3 | Guess 4 | Guess 5 |
|---|---|---|---|
| Real people | 8% | 6% | 4% |
| Realistic player | 11% | 10% | 5% |
| Strong player | 35% | 16% | 5% |

The strong player drops greens on purpose, to test more letters at once. Real people rarely do that.

### Does it hold up?

We then compared the realistic player with numbers we hadn't tuned it to:

| | Realistic player | Real people |
|---|---|---|
| Average score, even-numbered puzzles | 4.24 | 4.20 |
| CRANE slower than SLATE by | 0.05 | 0.05 |
| STARE slower than SLATE by | 0.06 | 0.07 |
| ADIEU slower than SLATE by | 0.27 | 0.36 |
| Games lost, starting with SLATE | 2.9% | 1.7% |
| Games lost, starting with ADIEU | 4.5% | 3.6% |

The opener and loss figures come from the New York Times, which looked at 515 million games. They weren't a completely blind test, because the loss figures are what first showed us that an earlier version of the player was wrong.

The Times couldn't say whether ADIEU is a bad opener or is just popular with more casual players. Our player is the same person whichever word they open with, and still loses 0.27 of a guess with ADIEU. That suggests about three quarters of the gap is the word itself.

### What we got wrong

Our first realistic player struggled to think of rare words, and lost far too often. The second forgot whole guesses, greens included, at any point in the game. The third did the same, but mostly later on. We predicted that real people would drop a green at guess 3 either 24% or 16% of the time, depending on whether the second or third version was right. The real figure was 8%, so neither was. The fourth version, used above, mostly keeps its greens.

The four versions gave the first two words 61%, 49%, 61% and 54% of the benefit. That's why we say "roughly half" and not "54%". The exact figure depends on what kinds of mistakes you think people make.

## What this doesn't show

- **These are simulations.** Nobody has memorised the sheet and had their scores tracked.
- **The player never forgets a rule.** For a real person, the later rules are probably worth less than this.
- **The realistic player isn't perfect.** It loses a bit too often, and is only moderately good at telling which words people find hard (a correlation of 0.56).
- **The real scores are a biased sample.** They come from people who chose to post on Twitter. The shared grids also include no lost games and no hard mode games.
- **The rules were chosen and ordered for the strong player.** A sheet designed for the realistic one might use different words.
- **It uses the original answer list.** The New York Times has changed the list since.

## Who did this first

David Rusin [found CRANE and SPILT](https://web.ma.utexas.edu/users/rusin/wordle/) before we did, by April 2023, along with about 30 extra rules for never losing. Others have looked at simple strategies for people, including [Anderson and Meyer](https://arxiv.org/abs/2202.00557) and [Greenberg](https://arxiv.org/abs/2408.11730). We didn't find anyone who had measured what each extra memorised rule is worth, or tested it on players who make mistakes, but we could have missed it.

## Check it yourself

The code is in [research](../research/README.md), with steps for getting the same numbers.

## Data

These files aren't included, but the steps above say where to get them.

- **Daily scores, 2022:** [data for the 2023 Mathematical Contest in Modeling, Problem C](https://www.comap.org/membership/member-resources/item/predicting-wordle-results), from COMAP. We corrected the spelling of five answers and left out one day whose percentages added up to 126.
- **Shared grids:** [Wordle Tweet Data](https://github.com/MariamElamrawy/Wordle-Tweet-Data) by Mariam Elamrawy. We kept only the puzzle numbers and colours.
- **Openers and losses:** [Seven Things We Learned Analyzing 515 Million Wordles](https://www.nytimes.com/2023/12/17/upshot/wordle-bot-year-in-review.html), The New York Times, December 2023.
- **Which words people know:** [word prevalence norms](https://osf.io/g4xrt/) by Brysbaert and colleagues, 2019 (CC BY-NC-SA 4.0).

Averages in the curve count a lost game as 7 guesses. The opener comparisons count it as 7.5 and leave out games won on the first guess, as the Times did. The realistic player is really six players with different habits, each playing a share of the games. Their shares of the benefit could be off by about 2 percentage points from chance alone.
