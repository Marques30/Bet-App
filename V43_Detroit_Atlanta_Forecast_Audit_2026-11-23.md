# NBA V4.3 — Detroit at Atlanta: independent forecast/outcome audit

**Audit prepared:** 2026-11-23 JST  
**Game ID:** `0022600280`  
**Scope:** Independent external review of a user-provided Termius screenshot of a locked V4.3 prediction. This file does not modify any registered V4.3 source records, settlement records, or server archives.

## Originally recorded prediction

| Field | Value |
| --- | --- |
| Contract | `KXNBAGAME-26NOV22DETATL-ATL` |
| Outcome / side | Atlanta Hawks home win, YES (includes overtime) |
| Saved model probability | `0.4418756371062328` (44.1876%) |
| Opposite-side modeled probability | `0.5581243628937672` (55.8124%) |
| Model sensitivity range | `0.4346164506456107` to `0.44913482356685486` — explicitly **not a confidence interval** |
| Paper-lock timestamp, independently shown in earlier Termius screenshots | `2026-11-22T19:30:00.949430+00:00` = 2026-11-23 04:30:00.949 JST |
| Original model decision | `PAPER_ONLY_ABSTAIN` |
| Kalshi stream at decision | `KALSHI_STREAM_CREDENTIALS_UNAVAILABLE` |
| Qualifying quote | `KALSHI_QUOTE_UNAVAILABLE`: timestamped quote rejected at receipt |
| Quote-specific fees | Unverified / unavailable |
| Position placed by model | None documented; paper abstention |

**Source:** User-provided Termius screenshots within this conversation (Nov 23 JST), showing `probability`, `side: yes`, `type: home_win`, contract rules, and market reasons. These are screenshot-level observations, not direct verification against the immutable Droplet journal or independent server connection.

## Official result and scoring

- Official game: Detroit Pistons 97, Atlanta Hawks 107, November 22, 2026 U.S. date (November 23 JST). Atlanta home win YES resolved true.
- Authoritative result: https://www.nba.com/game/det-vs-atl-0022600280
- Outcome indicator: `y=1` for Atlanta home win.
- Brier score: `(0.4418756371062328 - 1)^2 = 0.31150280445557355`.
- Log loss (natural log): `-ln(0.4418756371062328) = 0.8167268005077672`.

This is **one** forecast observation. It does **not** establish model calibration, prediction edge, return on investment, or overall validation. A correctly calibrated 44% event sometimes occurs.

## Still missing for an end-to-end qualifying trade evaluation

1. A qualifying contemporaneous executable Kalshi market quote including matching event and receipt timestamps, side, price, available size and exact fee schedule.
2. A compliant pregame NBA data snapshot and player evidence, where required by the registered protocol.
3. Proof of automatic result settlement and unchanged append-only record chain in the deployed system.
4. Prospective replicated results on untouched future games.

**Status:** One saved model probability can now be scored against the final game result. **A full price- and fee-inclusive evaluation is still blocked**, and original `PAPER_ONLY_ABSTAIN` must not be changed or rewritten. This audit must not be uploaded as a backdated original lock.
