# Handoff to Codex

Extract this ZIP, then open the extracted `nba_v4_research` folder in Codex.

Starter instruction to paste into Codex:

> Read AGENTS.md, README_START_HERE.md, and the V4 source. Run all tests before modifying anything. Treat the model as a paper-only NBA probability research system. The training data currently ends November 18, 2026 ET (222 games). First verify and safely import complete finalized NBA game results with exact source URLs, then investigate pre-tipoff official player availability and actual possession/pace features. Use time-stamped data, no hindsight leakage, no invented player statistics, and measure whether any change improves on the locked V2 and V3 baselines using an unseen later chronological holdout. Keep all outputs PAPER_ONLY_ABSTAIN. Implement reproducible tests and reports for every change. Do not recommend real-money bets.

CLI:

```
python -m pip install -r requirements.txt
OPENBLAS_NUM_THREADS=1 python -m unittest -v test_v4.py test_workflow.py
OPENBLAS_NUM_THREADS=1 python v4_engine.py --benchmark
OPENBLAS_NUM_THREADS=1 python v4_engine.py --recent-audit
OPENBLAS_NUM_THREADS=1 python v4_engine.py --ticket examples/nov17_ticket.json
```

The sample November 17 ticket is retrospective only. The supplied feature JSON is a **blank template**, not a verified player-data feed. The package does not auto-download or authenticate NBA statistics.
