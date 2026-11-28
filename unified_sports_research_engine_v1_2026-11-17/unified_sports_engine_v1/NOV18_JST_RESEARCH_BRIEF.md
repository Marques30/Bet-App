# Wednesday, November 18, 2026 — Japan research board

## Data status
- NBA V3 training scores through Nov 15 ET, unverified against independent source inside package, and not updated for Nov 16 games or final injury reports.
- NHL and NFL do not yet have trained historical model datasets; the engine **abstains** rather than fabricating forecasts.
- No actual executable Kalshi prices, transaction fees or combo RFQ quotes are included.
- No pick below is certified as a positive expected-value wager.

## NBA simulation rankings (probability of moneyline outcome)

| JST | Fixture | Model-favored side | Preliminary simulated chance |
|---|---|---|---:|
| 13:00 | Charlotte Hornets @ LA Lakers | Lakers | 84.4% |
| 10:00 | Detroit Pistons @ San Antonio Spurs | Spurs | 71.3% |
| 12:30 | Utah Jazz @ LA Clippers | Clippers | 62.4% |
| 10:00 | Portland Trail Blazers @ Minnesota Timberwolves | Timberwolves | 55.9% |
| 09:30 | New York Knicks @ Toronto Raptors | Knicks | 53.8% |

**For a non-Lakers research shortlist:** Spurs first; Clippers second but weaker. Without executable prices, the engine cannot identify a profitable combo.

## NHL — watchlist, not modeled predictions

| JST | Fixture | Watchlist | Reason for further research |
|---|---|---|---|
| 09:00 | LA Kings @ Boston Bruins | Bruins | Strong season record vs Kings, but goaltending unconfirmed |
| 10:00 | Nashville Predators @ Minnesota Wild | Wild | Strong season record, but goalie unconfirmed and price may be expensive |

Nine other NHL games are in `data/fixtures.json` and `reports/nov18_jst_screen.json`. Their probabilities are intentionally blank until real history is added.

## NFL
None on Nov 18 JST. Next: Indianapolis Colts @ Houston Texans, Friday Nov 20 **10:15 JST**. NFL model not yet trained.

## Cross-sport combo test
The demonstration Spurs + Bruins combo returns **`ABSTAIN_INCOMPLETE_CROSS_SPORT_MODELS`** rather than a number. It is not a wager recommendation. The ability to abstain is an intended safeguard, not a malfunction.

## Schedule sources
- [NBA schedule](https://nbacalendar.com/schedule/2026-11-17/)
- [NHL schedule](https://www.nhl-schedules.com/season/2026-2027/11/17/)
- [NFL schedule](https://media.nfl.com/content/dam/communications/football-communications/2026/news/05%2014%2026%20-%202026%20NFL%20Schedule%20-%20By%20Week.pdf)

Use the model for prospective paper predictions until each sport has validated calibration and quote-aware performance over many unseen games.
