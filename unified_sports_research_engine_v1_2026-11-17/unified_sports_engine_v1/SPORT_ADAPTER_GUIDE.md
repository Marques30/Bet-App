# Extending the engine to additional sports

The framework supports a shared fixture object, daily screening, market-value checks, prospective tracking, and combo simulation. Forecast models **must be sport-specific**.

Current initial adapters:
- NBA: Bayesian team offense/defense, heavy-tailed bivariate points and chronological audit.
- NHL: shrinkage goals model and tied-game OT approximation, **untrained pending historical results**.
- NFL: shrinkage scoring model and heavy-tailed points simulator, **untrained pending historical results**.

Planned independent adapters (not implemented):
- Soccer: explicitly model 3-way 90-minute outcomes (home/draw/away), extra time and penalty shootouts as separate markets; xG and availability.
- MLB: starting pitchers, bullpen usage, run distribution, park factor, extra innings.
- Tennis: sets/games, surface, best-of format, retirements and settlement.
- NCAA basketball/football: transfer/lineup risk and different leagues/rules; cannot simply reuse pro model coefficients.
- Combat sports: fighter-level distributions, method-of-victory and injury/withdrawal settlement.

To add another sport properly:
1. Map an authoritative history feed into `date,away,away_pts,home,home_pts`, with the real settlement unit and competition identifier.
2. Create a `ScoreModel`-compatible adapter returning simulated outcomes for the same fixture consistently.
3. Implement sport-specific event semantics and contract settlement. Avoid common-NBA assumptions.
4. Perform chronological season-by-season holdout and compare with contemporaneous market prices.
5. Add coverage, calibration, and leakage tests before reporting any probabilities. If data aren't sufficient, return `ABSTAIN` instead of guessing.
6. Add fixtures from a verified schedule, price snapshots, and notes on lineups/injuries/fatigue/weather/goalies.

This framework is **not connected to external accounts** and has no wager placement features.
