# NBA V4 v0.2 — reproducible, paper-only research engine

**Built/updated November 20, 2026 (JST). STATUS: EXPERIMENTAL — NO DEMONSTRATED BETTING EDGE.**

This is a real, runnable Python project. It extends the archived V2/V3 work with a coherent multi-game simulator, point-in-time player/pace feature *scenarios*, results ingestion, additional diagnostics, abstention gates, and paper forecasts. It does **not** implement validated causal player-impact forecasts, automatic injury data feeds, a real-money betting recommender, or any trade execution. A large Monte Carlo run cannot make an inaccurate model accurate.

## Exactly what is available

| Component | Status and limitations |
|---|---|
| Legacy V2 offense/defense | Preserved, 20-day half-life, tested against V3 on identical prior-game samples |
| Legacy V3 offense/defense | Preserved, 45-day half-life, stronger regularization and test methodology |
| V4 ensemble | Fixed 50/50 mixture, not optimized or proven better |
| Coherent joint simulations | Implemented. Same-game markets share simulated scores; global V2/V3 choice and posterior coefficient draws are shared across games. Tie resolution is an uncalibrated overtime heuristic. No true cross-game injury correlations. |
| Individual scoring simulation | Student-t residuals, model parameter uncertainty and within-game correlation; not individually calibrated by threshold |
| Source-dated player and pace scenario | Implemented as an **optional unvalidated what-if**. Requires source URLs, timing, known player status, expected/baseline minutes and pregame on/off offense/defense metrics. Blocks uncertain/questionable or unsupported data. Results are never described as causal effects. |
| Staleness/quote/lineup filters | Implemented. Missing official reports, unknown prices or data, late feature timestamps and unvalidated edge trigger `PAPER_ONLY_ABSTAIN`. This status never changes to authorize wagering. |
| Game-result refresh and provenance | 25 additional completed 2026-27 NBA games, November 16–18 ET, manually crosschecked against CBS and TOPICAL scoreboards, with per-date input files and audit log. |
| Data range | 222 results from October 20–November 18, 2026 ET. **November 19+ results are not bundled**. |
| Paper-tracking tool | Append-only JSONL with UTC timestamp/hash; rejects recording a forecast after any selected tipoff |
| Historical evaluation | Brier, log loss and per-probability-bin calibration, evaluated in chronological game-date windows on V2/V3/V4 with common cutoff. No archived executable odds. |

## Tests and commands

Python 3.10+, NumPy and SciPy:

```bash
python -m pip install -r requirements.txt
OPENBLAS_NUM_THREADS=1 python -m unittest -v test_v4.py test_workflow.py
OPENBLAS_NUM_THREADS=1 python v4_engine.py --benchmark
OPENBLAS_NUM_THREADS=1 python v4_engine.py --recent-audit
OPENBLAS_NUM_THREADS=1 python v4_engine.py --ticket examples/nov17_ticket.json --simulations 18000
```

Use `--player-snapshot examples/feature_snapshot_template.json` **only after filling it with actual validated pregame data**; the blank template intentionally fails checks. The sample ticket is historical and will never represent a current bet.

For an upcoming paper prediction, create your own ticket JSON with: `asof_date_et`, `forecast_at_et` (ISO timestamp with `-05:00`/`-04:00`), and `legs` containing `away`, `home`, `type`, `line` when needed, and `tipoff_et`. Teams must match the historical CSV. A missing or after-tipoff source is rejected. To lock an upcoming research forecast:

```bash
OPENBLAS_NUM_THREADS=1 python paper_log.py --ticket path/to/upcoming_ticket.json
```

For manual final results from a checked source:

```bash
python import_results.py --file new_finals.csv \
  --source-url 'https://www.nba.com/games?date=YYYY-MM-DD' \
  --verified-by 'reviewer who crosschecked final scores' \
  --asof-date-et 2026-11-22 --confirm-final --dry-run
```

Remove `--dry-run` after verifying every game. Do not import today's still-running games or partial matchdays and pretend the dataset is complete. `import_results.py` validates schema, chronology, known teams, duplicates, ties and basic plausibility, but **cannot authenticate source websites or guarantee a slate is complete**.

## V2 vs V3 vs V4 — retrospective results

Lower Brier scores are better. All three are evaluated with their own fixed settings and exactly the same prior games before each evaluation day.

### Earlier 37 games (Nov 11–15 ET; already inspected)

| Market | V2 | V3 | V4 |
|---|---:|---:|---:|
| Home win | 0.1945 | 0.1968 | 0.1956 |
| Over 229.5 | 0.2080 | 0.2081 | 0.2080 |
| Under 240.5 | 0.1923 | 0.1945 | 0.1934 |
| Away points under 126.5 | 0.1208 | 0.1204 | 0.1206 |

### Newly appended 25 games (Nov 16–18 ET; already inspected)

| Market | V2 | V3 | V4 |
|---|---:|---:|---:|
| Home win | 0.2868 | 0.2863 | 0.2865 |
| Over 229.5 | 0.1989 | 0.2010 | 0.1999 |
| Under 240.5 | 0.1323 | 0.1307 | 0.1314 |
| Away points under 126.5 | 0.1799 | 0.1830 | 0.1814 |

**Interpretation:** The three recent game dates show poor winner probabilities. V4 has not demonstrated improvement over V2 or V3. The audits are very short and retrospectively examined; probability bins are especially noisy. These are NOT profitable-betting or future-accuracy guarantees.

### Historical November 16–17 four-leg combo replay

- Same preserved as-of date as the prior ticket: November 16, trained on 197 games through Nov 15 only; later games are **excluded by the cutoff**.
- Current V4 coherent 18,000-draw replay: **37.789%** joint simulated hit rate, MC sampling 95% interval ~37.08%–38.50%. **This interval excludes most model error and must not be mistaken for real-world confidence.**
- Historical ticket gross break-even was ~39.85%, before additional fees. The baseline would not have justified that ticket; observed four-leg result was 2/4.
- There are no actual player-snapshot inputs for that ticket, so the injury-adjusted scenario is **disabled**; no retrospective player impact is fabricated.

## File map

- `v4_engine.py`: common V2/V3 estimates, V4 event mixture, retrospective audit, staleness and evidence gates.
- `v4_simulation.py`: coherent matched-game joint-score simulations.
- `v4_features.py`: timestamped optional pace/on-off scenarios and gating. **Not a trained player-adjusted model**.
- `import_results.py`: audited, manual score updates.
- `paper_log.py`: immutable-by-append paper prediction records.
- `data/nba_results.csv`: 222 games through November 18 ET.
- `data/finals_2026-11-{16,17,18}.csv`, `data/import_audit.jsonl`: independently crosschecked daily score additions and provenance.
- `legacy_v2/`, `legacy_v3/`: original reference source and historical data, unmodified.
- `reports/`: reproducible game-window diagnostics and historical ticket replay.
- `examples/`: finished historical ticket and blank feature snapshot template.
- `test_v4.py`, `test_workflow.py`: full repeatable test suite.
- `AGENTS.md`, `CODEX_HANDOFF.md`: ready for a Codex repository/workspace.

## Data provenance

2026-11-16: https://www.cbssports.com/nba/schedule/20261116/

2026-11-17: https://www.cbssports.com/nba/schedule/20261117/

2026-11-18: https://www.cbssports.com/nba/schedule/20261118/

Crosscheck: https://basketball.topical.live/games/ . Official date-by-date game counts: https://www.nba.com/games?date=2026-11-18 . Earlier archived scores originated from the V2/V3 package and have **not** been comprehensively reaudited. NBA.com schedule pages have not been used as programmatic score extraction here.

## Remaining research work (not completed)

1. Build a point-in-time, multi-season player/minutes/injury and possessions dataset with verified snapshots, rather than relying on late or postgame box scores.
2. Fit and independently validate a player/pace model on earlier years, with locked future periods; quantify whether it improves Brier/log loss, tail calibration and score MAE against V2/V3 and independent **market-consensus** baselines.
3. Add properly calibrated joint confidence intervals, settlement logic including exact overtime treatment, and full quote/bid/ask/fee archives if evaluating predicted market outcomes. Keep real-money betting out of the project until credible evidence exists; no guaranteed profitable model can be offered.

**No trading API or order placement is present. All research outputs must be treated as experimental.**
