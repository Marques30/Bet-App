# NBA Combo Research Model — November 11, 2026 U.S. slate / November 12 JST

## Verdict
The model **does not support a positive expected value** at the Kalshi screenshot quote of $2,000 cost and $4,335.57 payout. Its five-leg ticket has an approximately 30.1% success frequency in the model, versus a 46.1% break-even threshold. This is not a validated betting forecast or financial recommendation.

## Data and cutoff
- Historical input: 160 NBA games, October 20 through November 10, 2026, from https://basketball.topical.live/games/ (manually transcribed); cross-checked against NBA.com recaps.
- Scheduled targets: LAL @ MIL; SAS @ CHI; GSW @ HOU; DEN @ MEM on November 11, 2026 (U.S. date).
- No game results from November 11 used in training. No live Kalshi executable orders, archived quotes, or lineups guaranteed.

## Exact contracts modeled
1. Lakers to win over Milwaukee.
2. NO — Lakers win by over 24.5 points (Lakers do not win by 25+).
3. Spurs to win over Chicago.
4. NO — Houston Rockets score over 126.5 (Houston scores <=126).
5. NO — Denver/Memphis combined points over 244.5 (combined <=244).

The first two contract conditions both involve the Lakers: to win both, Lakers must win by 1-24. This is a **five-market-selection ticket** in the screenshot (not six selections; two belong to the same game), following the Raptors' removal.

## Model
- Regularized Bayesian-type team score model, scores = league base + team offense + opponent defense + home advantage.
- Prior offense/defense effects Gaussian (SD 8 points), home court (1.5 points per team score), recency-weight half-life 20 days; scoring noise SD 13.
- Posterior parameter uncertainty shared across matches, plus game-specific correlated Student-t(8) shocks, with in-game residual correlation estimated from walk-forward predictions.
- 220,000 future simulations, plus 90,000 simulations per adverse/favorable scenario; fixed random seeds.
- Model **does not** simulate overtime separately or incorporate verified final lineups, possession-by-possession data, referee crew, market microstructure, or team injury value adjustments. Thus uncertainty remains large.

## Held-out historical test
Rolling daily evaluation: train only on games from prior dates, test that day's scheduled completed games; starts after at least 55 prior games. 104 test games / 208 team scores.

- Team score mean absolute error: model 9.78, simple away/home baseline 10.31.
- Home winner Brier score: model 0.2087, baseline 0.2525 (lower is better).
- Team scoring <=126.5 Brier score: model 0.1111, baseline 0.1092. **Model was slightly worse on this scoring threshold**, so no evidence of reliable prop-market advantage.

This prequential test is small and uses fixed modeling assumptions; it does not prove future profitability or robustness across seasons. No historical Kalshi execution/fees dataset was used.

## Simulated results
- Lakers win: 81.2%
- Lakers do not win by 25+: 69.9%
- Lakers win by 1-24 (both conditions): 51.1%
- Spurs win: 85.6%
- Rockets <=126: 85.7%
- DEN+MEM <=244: 80.7%
- All of the above: 30.1%
- Adverse input scenario: 16.9%; favorable input scenario: 36.1%. These are stress tests, NOT statistical confidence bounds.
- Expected net at displayed quote if simulation were accurate: approximately -$695 per $2,000 ticket. Not adjusted for additional trading fees or possible quote changes.

## How to reproduce

```bash
python -m pip install numpy scipy
python kalshi_nba_model.py
```

Outputs `model_report.json`, `season_scores.csv`, and `walkforward_predictions.csv`.

## Modeling caution
Even 220,000 simulated games cannot overcome uncertain assumptions, especially with only 9-12 prior games per target team. Probabilities should be interpreted as exploratory, not calibrated chances. Do not fund a real-money wager solely based on this model.
