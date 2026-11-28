# Unified Sports Research Engine v1.0
**Built November 17, 2026 JST · NBA + NHL + NFL research · NOT a validated system for profitable wagering**

## What is real and what is not

- **NBA:** Reuses the previous user's *NBA V3* implementation, its 197-game results dataset through **Nov 15, 2026 ET**, and development-only residual variance estimates. The earlier retrospective holdout covered **37 games on five dates**; results are promising *relative to a simple baseline* but **do not establish market-beating performance**. Historical data came from a prior conversation artifact; they have not been independently audited against an official feed in this package. NBA forecasts must be refreshed after final scores; the engine **abstains** once the data become more than four days stale.
- **NHL:** A sport-specific weighted attack/defense, home-ice **Poisson goals** model is implemented. An approximate overtime/shootout tie-break is included for full-game moneylines. **Zero verified historical NHL game results are bundled.** This adapter refuses to forecast until sufficient real games are imported. **Starting goalies are not automatically pulled in.** Its placeholder variance settings have not been calibrated.
- **NFL:** A separate weighted points-scored/allowed model and heavy-tailed score simulator is implemented. **Zero verified historical NFL game results are bundled.** This adapter refuses to forecast until sufficient data are imported. **QB status, EPA/play, injuries, weather, and tie-specific settlement rules** are not yet integrated; an NFL output after providing results would still be provisional.
- **Other sports:** Add as independent adapters. There is no universal mathematical formula appropriate for tennis, MLB, soccer, UFC, etc. This is a unified framework for expanding to those sports, not a claim that they are already modeled.

**No engine component has demonstrated a reliable positive edge against executable Kalshi prices.** A model probability is NOT an outcome guarantee, and no quote is invented.

## November 18, 2026 (Japan) research screening

- There are **5 NBA games** (US Nov 17); model favors **Lakers (~84.4%)**, **Spurs (~71.3%)**, **Clippers (~62.4%)**, **Timberwolves (~55.9%)**, and **Knicks (~53.8%)** in preliminary simulations.
- There are **11 NHL games**. Bruins vs Kings and Wild vs Predators are **qualitative watchlists only**, not engine-generated probabilities; no NHL training data are present. Starting goalies are not confirmed in the checked sources.
- There are **0 NFL games** that day. Colts at Texans is **Friday Nov 20, 10:15 JST**.
- **No real-money combo is recommended**. The illustrative Spurs + Bruins combo returns `ABSTAIN` because NHL data are not trained. These are matchup research candidates, not validated edges.

Fixture sources, not probabilities:
- NBA US Nov 17: https://nbacalendar.com/schedule/2026-11-17/
- NHL US Nov 17: https://www.nhl-schedules.com/season/2026-2027/11/17/
- NFL Nov 19: https://media.nfl.com/content/dam/communications/football-communications/2026/news/05%2014%2026%20-%202026%20NFL%20Schedule%20-%20By%20Week.pdf
- NHL starter projections (unconfirmed): https://www.dailyfaceoff.com/starting-goalies/2026-11-17
- Kalshi combo markets: https://help.kalshi.com/en/articles/13823820-combos

## Architecture

1. `sports_engine.py`: Fixtures, time zones, separate sport-native models, binary-market evaluation, same-game-coherent simulations, cross-game combos, walk-forward audit/abstain.
2. `legacy_nba_v3/`: Frozen existing NBA V3 methodology and original data, with generalized history loading so future final games can be appended. The *model settings* remain fixed instead of being tuned after watching results.
3. `market_evaluation.py`: Price/fee arithmetic. **No verified quote ⇒ no expected-value claim.** An apparently positive point-estimate EV is still tagged unvalidated.
4. `import_results.py`: Appends dated historical score CSVs; conflicts and future-result leakage are rejected. **You must verify data source yourself**; importer cannot verify authenticity.
5. `cli.py`: User interface: daily screen, forecast, research combo, retrospective audit.
6. `test_engine.py`: Repeatable unit tests, including same-game correlation and missing-data abstention.
7. `data/fixtures.json`: Verified upcoming fixtures with UTC ISO timestamps; displayed and filtered in **Asia/Tokyo**.
8. `reports/`: Reproducible preliminary November 18 slate output and abstention demo.

## Dependencies and reproducibility

```bash
python -m pip install numpy scipy
cd unified_sports_engine_v1
python -m unittest -v test_engine.py
python cli.py screen --date-jst 2026-11-18
python cli.py screen --date-jst 2026-11-18 --sport NBA
python cli.py combo examples/research_combo_spurs_bruins.json
python cli.py combo examples/nba_margin_combo.json
python cli.py audit --sport NBA
python cli.py audit --sport NHL
```

**Refresh training results** (after scores are final and only for *future* games):

```bash
# Input format: date,away,away_pts,home,home_pts
# Use the exact team naming scheme present in the historical file.
python import_results.py --sport NBA --source new_nba_scores.csv --forecast-date-et 2026-11-18
python import_results.py --sport NHL --source nhl_results.csv --forecast-date-et 2026-11-18
python import_results.py --sport NFL --source nfl_results.csv --forecast-date-et 2026-11-20
```

The NHL adapter won't predict until it has ≥100 distinct games across ≥20 dates and ≥16 teams. NFL requires ≥100 games across ≥30 dates and ≥16 teams. Those are **minimum technical data sufficiency constraints**, not proof of calibration. See `backtest('NHL')` / `backtest('NFL')` for a retrospective diagnostic once enough data are present.

Update `data/fixtures.json` from a verified schedule as new dates approach. The engine does not scrape or monitor schedules automatically; it only evaluates what has been explicitly supplied and verified. For a real-money decision, require time-stamped player/injury/goalie/weather features, contract rules, and an executable quote snapshot.

## Combo logic and market value

A binary contract with payout $1 has gross break-even probability:

```
(purchase_price_cents + all_per_contract_fees_cents) / 100
```

A quoted combo with dollar cost C, total payout R, and fees F has break-even `(C + F) / R`. Kalshi combos use a dedicated RFQ order book; **do not multiply individual contracts to claim an executable combo payout**.

Same-game legs are evaluated on the **same simulated scores**. Distinct games are modeled as independent **conditional on the model**. That is an assumption, not proof that real-world legs are uncorrelated. Monte Carlo standard error is much smaller than the true **model uncertainty**; the engine never represents scenario count as model validation.

## Validation requirements before making real-money claims

- Collect multiple prior seasons per sport; verify final scores and timestamps against authoritative sources.
- Backtest using chronological walk-forward splits; make all feature information available *only* as of that pregame timestamp.
- Compare Brier/log-loss, calibration, and outcome-specific error **against public market prices**, not only league-average baselines.
- Lock all probabilities and market quotes prospectively and run enough out-of-sample games to estimate uncertainty.
- Audit injury-adjustment and goalie/QB inputs, overtime and contract-settlement semantics, RFQ fill, liquidity, and transaction fees.
- Compute lower confidence bounds on prospective model edge. If not confidently above cost: **NO EDGE ESTABLISHED**.

Because the model hasn't passed those tests, treat it as **research/paper-trading software**. In particular, do not use it to justify increasing stakes after recent wins or losses.
