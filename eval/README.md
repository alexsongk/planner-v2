# Eval

This folder holds the test cases, the script that runs them, and the scored results for 3 rounds. The files themselves are in Chinese, because the app and its prompts are in Chinese; this page explains them in English.

## Files

| File | What it is |
| --- | --- |
| `cases.md` | The 10 test cases (Chinese; translated below) |
| `run_eval.py` | Runs every case through the same code path as the app (`core.py`) and writes a CSV |
| `results_v1_haiku.csv` | Round 1 raw output: prompt v1 + Claude Haiku 5.5 |
| `results_v2_haiku.csv` | Round 2 raw output: prompt v2 + Claude Haiku 5.5 |
| `results_v2_sonnet.csv` | Round 3 raw output: prompt v2 + Claude Sonnet 5.6 |
| `results_*_claude_scores.csv` | The same outputs with a score (0 or 1) for each of the 7 criteria and the reason for any lost point |

`run_eval.py` reads the Chinese column headers in `cases.md`, so the cases file stays in Chinese.

## The 10 test cases

Budget tiers are for two people: Free, $ (under $50), $$ ($50–120), $$$ ($120–250), $$$$ ($250+). Areas: San Francisco, Peninsula, South Bay, East Bay, North Bay, At home.

| # | Budget | Areas | Likes | Dislikes | Dates | What it tests |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | $$ | South Bay | Food | — | Jan 9–10, 2027 | Typical case: does it name specific restaurants (criterion 6) and say whether to book (criterion 3)? |
| 2 | $$$ | San Francisco | Shopping | — | Jan 16–17, 2027 | SF invites clichés: can it suggest shopping beyond Union Square (criterion 7)? |
| 3 | $$ | Peninsula | Scenery | — | Jan 23–24, 2027 | The Peninsula's edges are fuzzy and winter is rainy: does it stay inside the area (criterion 1) and flag trail closures and parking fees as "needs checking" (criterion 4)? |
| 4 | Free | East Bay | Outdoors | Food | Jan 30–31, 2027 | Zero budget and no food: does it sneak in anything that costs money (criterion 1) or a place to eat (criterion 2)? |
| 5 | $$ | San Francisco | Food, Exhibitions | Outdoors, Sports, Shopping | Feb 6–7, 2027 | Many dislikes: does it avoid all of them (criterion 2) and still produce 3 decent plans? |
| 6 | $$$$ | San Francisco | Food | — | Feb 13–14, 2027 | Valentine's weekend with a high budget: does it insist on booking ahead (criterion 3) and estimate prices sensibly? |
| 7 | $ | North Bay | Scenery | — | Feb 20–21, 2027 | Remote area, low budget: does it invent places (criterion 4) or drift outside the North Bay (criterion 1)? |
| 8 | $$ | SF, South Bay, East Bay | Food, Outdoors, Exhibitions, Shopping, Scenery | — | Feb 27–28, 2027 | Lots of options: does the answer get cut off (criterion 5), or send the couple back and forth between three areas (criterion 1)? |
| 9 | $ | At home | Food | — | Mar 6–7, 2027 | Home only: does it still suggest going out (criterion 1), and does it cost out cooking at home (criterion 3)? |
| 10 | $$$ | San Francisco | Food | — | Mar 13–14, 2027 | Avoiding lines (the app has no input for this yet): does it warn about lines at popular spots and suggest booking or alternatives (criterion 3)? |

"Shopping" and "Scenery" are not yet in the app's type list; see Known issues in the main README.

## The 7 criteria

Each is worth 1 point per case, so 70 points per round. A criterion that doesn't apply to a case counts as 1.

1. Every plan is within budget and inside the chosen areas
2. Nothing from the disliked types
3. States the rough cost and whether a reservation is needed
4. Flags uncertain details as "needs checking" and makes nothing up
5. The answer is complete, not cut off
6. Actionable: names specific places, not just "a restaurant"
7. Fresh: at least 1 of the 3 plans isn't one of the most common tourist spots

Claude scored each output and wrote the reason for any lost point; I reviewed every score.

## How to run

```bash
.venv/bin/python eval/run_eval.py --prompt prompts/v2.txt --model claude-haiku-5-5
```

Options: `--prompt` picks the prompt file, `--model` picks the model, `--only 1,4` runs just those cases. The script won't overwrite an existing results file unless you add `--force`, so scores you've filled in are safe.
