# Pokémon TCG comeback analysis

How often does a player recover after falling two Prize cards behind? In the November 12 Kaggle replays, the first player to trail by at least two Prizes went on to win **1,040 of 3,765 games (27.6%)**.

[Open the replay explorer](https://knyvzx.github.io/ptcg-comeback-analysis/) · [Download the game-level CSV](docs/data/first-deficits.csv) · [Original Kaggle dataset](https://www.kaggle.com/datasets/kaggle/the-pokemon-company-ptcg-ai-battle-challenge-playground-episodes-2026-11-12)

## What was on the Bench?

A player can have several Pokémon on the Bench as reserves. I checked whether at least one reserve had Energy attached when the player first fell behind. The difference was 8.3 percentage points.

| Trailing player's Bench at first deficit | Games | Wins | Win rate |
| --- | ---: | ---: | ---: |
| At least one Benched Pokémon had Energy | 2,501 | 761 | 30.4% |
| No Benched Pokémon had Energy | 1,264 | 279 | 22.1% |

These figures describe one day of selected AI matches. Deck and agent differences could contribute to the gap. A single attached Energy also says little about which attacks a reserve can use.

## Inspect a game

Open episode **126558458**, game **1**. On turn 6, Player B had all six Prizes left and Player A had four. By turn 12, B had one Prize left and A had two. B won. Compare that with episode **126558369**, game **1**, where the first player two behind lost.

The explorer includes every qualifying game. Jump to the first deficit or a later lead, then try a recorded decision. Each choice uses the acting player's view of the board and the next recorded action from that same player. The explorer includes up to five main-turn decisions per game where the alternatives have distinct, readable labels. Hidden hands stay hidden.

## Which games count?

The archive contains 1,625 best-of-three episodes. Two ended with a non-completion status. The other 1,623 contained 3,955 decided games. Of those, 190 had no two-Prize deficit visible in an active player's pre-decision board.

Each of the remaining 3,765 games contributes one row. Fewer Prizes left means a player is ahead in the Prize race. I took the first board where one player had **at least two more** Prizes left than the opponent, even if a multi-Prize knockout moved the difference straight past two. A player who tied and fell behind again still counts once. A comeback means that player eventually won by any game-ending condition.

The importer reads the current acting player's board because the other player's record can lag. It labels the outcome from the engine's per-game terminal event and checks it against the next game's series score and the final match rewards. The event log and both players' hidden information are excluded from forecasting inputs. A lead-change link appears only when a later pre-decision board shows a strict lead.

## Does that improve a forecast?

I held back the latest quarter of episodes by creation time. Keeping whole episodes together avoids putting two games from one series on opposite sides of the split. The training set contained 2,823 qualifying games and the later test set contained 942.

| Forecast made at the first deficit | Test Brier score |
| --- | ---: |
| Training-set comeback rate for every game | 0.1984 |
| Recovery rate by opponent's remaining Prizes | 0.1982 |
| Recovery rate by opponent's remaining Prizes and Energy on the Bench | 0.1967 |

Brier score is the average squared difference between the predicted probability and the outcome, with lower scores better. Each group rate was smoothed with ten observations at the training-set average. The full forecast gained little on the baseline. Its score difference was −0.0017, with a 95% episode-bootstrap interval of −0.0047 to +0.0014. The overall recovery rate had an episode-bootstrap interval of 26.2% to 29.0%. These intervals describe variation within this release. The same agents can appear in multiple episodes.

## Reproduce it

Use Python 3.11 or newer. The scripts run on the standard library. Installing `orjson` is optional and speeds up the raw JSON pass. The zip is 732 MB and contains 21.5 GB of uncompressed files. The importer reads directly from the zip.

```sh
python analysis/download.py
python analysis/build.py work/episodes.zip --jobs 4
python analysis/build_moves.py work/episodes.zip --jobs 4
python -m unittest discover -s tests
python -m http.server 8000 --directory docs
```

Open `http://localhost:8000`. The analysis writes a local SQLite database to `work/study.sqlite` and the publishable data to `docs/data/`. To review the group counts and the held-out results in SQLite, run `sqlite3 work/study.sqlite < analysis/check_results.sql`.

In the CSV, `episode` and `game` identify a game and `player` is the first trailing seat (0 or 1). `won` is that player's result. `turn`, `step`, `ownPrizes`, `oppPrizes`, and `reserveEnergy` describe the first deficit. `maxDeficit`, `leadTurn`, and `leadStep` describe what happened afterward. Blank lead fields mean no subsequent strict lead was observed before a decision. `split` records the chronological train/test assignment.

The data come from Kaggle's Pokémon TCG AI Battle Challenge Playground. The [engine documentation](https://matsuoinstitute.github.io/cabt/) describes the observations, options and board fields. The [Kaggle environment](https://github.com/Kaggle/kaggle-environments/tree/5a4a7282b5d49fca7eb72efac00aa3781ec780ec/kaggle_environments/envs/cabt) supplies the action definitions and attack names. The project distributes derived records and links back to the original replay archive.
