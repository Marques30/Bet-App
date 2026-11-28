# NBA V4 Codex project instructions

## Goal
Improve NBA score-probability **research accuracy** relative to original V2 and V3. This project is not a gambling execution system; do not recommend wagers or implement order placement, staking optimization, chasing losses, or promised profitability.

## Data integrity
- Keep `legacy_v2/` and `legacy_v3/` untouched. `data/nba_results.csv` is the mutable results source; every new game must be verified from a reputable final scoreboard with an entry in `data/import_audit.jsonl`.
- Use only information available **before the exact forecast timestamp**. All starting lineups, player on/off, availability, pace, quotes, and report URLs must be timestamped. Never backfill pregame fields from actual final box scores.
- If missing, stale, uncertain, or unauditable, return an abstention. Never invent scores, player estimates, official injury status, market prices, or source URLs.
- Important: current on/off impact math in `v4_features.py` is a **scenario**, not trained/causal injury estimation. Do not describe it as calibrated. Missing data disables it.

## Modeling and evaluation
- Maintain V2 (20-day) and V3 (45-day) as independent frozen baselines. The V4 50/50 mixture has not demonstrated improvement, including on 25 newly appended games from Nov 16-18 ET.
- All modeling changes must use a development set, tuning set, and truly unseen chronological holdout with multiple seasons. Match pregame data cutoffs exactly; comparison against season-average baseline alone is insufficient.
- Record calibration, Brier score, log loss, total-score error, tail-event coverage, and independent market-consensus forecasts at identical thresholds. Resample uncertainty by *game day* and report uncertainty honestly.
- Preserve same-game correlation. Shared matchup legs must evaluate the identical simulated final score. No real-money advice.

## Workflow
1. Read README and source. Run `OPENBLAS_NUM_THREADS=1 python -m unittest -v test_v4.py test_workflow.py` before editing.
2. Make focused changes, add tests, rerun tests and retrospective benchmark.
3. Keep all paper forecasts and cutoff metadata traceable, including `source_ticket`, timestamp, probability and source info. Do not cherry-pick winners.
4. Never call an exploratory 37-game retrospective audit 'independent validation'. Never claim 18,000 Monte Carlo samples create independent real-game evidence.
5. Keep CLI network access optional and clearly distinguish retrieved vs operator-verified data.

## Suggested next task
Add a time-stamped historical player/minutes/injury/possessions dataset from an auditable provider; train a shrinkage-based lineup/pace model on early seasons only; run blocked walk-forward ablations with separate later-season holdout; compare V2, V3, V4 and bookmaker forecast benchmarks. Leave the player-adjusted feature disabled until validated.
