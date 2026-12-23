# Checking the write-up

This is the code behind [How much does memorising Wordle words help?](../writeup/README.md) It works out what each memorised word or rule is worth, for a strong simulated player and a realistic one.

Everything is seeded, so you should get the same numbers as us. They're saved in `results.json`.

## Running it

From the main folder:

```
pip install -r requirements.txt openpyxl matplotlib
python sheet_stages.py
python research/order.py
```

The first step builds the cheat sheet and the second works out the best order to learn it in. That's all you need for the strong player's numbers after the first word.

The realistic player needs three downloads. Put them in `cache/research/` (make the folder if it isn't there) and keep their names:

| File | From |
|---|---|
| `2023_MCM_Problem_C_Data.zip` | [COMAP](https://www.comap.org/membership/member-resources/item/predicting-wordle-results), "Problem Data" |
| `tweets.csv.zip` | [Wordle Tweet Data](https://github.com/MariamElamrawy/Wordle-Tweet-Data) |
| `English_Word_Prevalences.xlsx` | [Word prevalence norms](https://osf.io/g4xrt/) |

They aren't included because they're other people's data. The tweets file has usernames in it. `data.py` keeps only the puzzle numbers and colours, and you can delete the file afterwards.

```
python research/data.py
python research/results.py
python research/versions.py
python research/chart.py
```

`results.py` and `versions.py` each take about 5 minutes on 10 cores.

## What each file does

| File | What it does |
|---|---|
| `player.py` | The simulated players, with every kind of mistake explained at the top |
| `realistic.json` | The six sets of habits that make up "the realistic player" |
| `match.py` | The search that found them: 40 random settings, keeping the closest six |
| `habits.py` | Measures dropped greens, lost yellows and wasted guesses from the colours |
| `order.py` | The best order to learn the rules in |
| `data.py` | Reads the downloads |
| `results.py` | The main results |
| `versions.py` | The same curve for all four versions of the realistic player |
| `results.json`, `versions.json` | Those numbers |
| `chart.py` | Draws the chart |
| `test_research.py` | Tests, no downloads needed |

## Two things to know

- **The realistic player is six players.** The six best matches from the search each play a share of the games. Real people differ, and it stops the result depending on one lucky setting.
- **`match.py` isn't the whole story.** We went through three earlier versions of the mistakes before this one, and looked at real data in between. The write-up says what they got wrong, and `versions.py` runs all four.
