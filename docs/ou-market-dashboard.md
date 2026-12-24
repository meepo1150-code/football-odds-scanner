# O/U daily dashboard and OU-P2

This release uses the existing manual and automatic collector. It does not make new requests, enable betting or change the execution registry. The dashboard has daily, research, ledger and classic views. All days use the existing Thai football day. Prices are time-stamped observations, never guarantees of execution.

## Frozen experiment

The design population is the first eligible scan per direct Pinnacle fixture through the 2026-10-31 football day. November is retrospective validation and December through the 24th is an already-seen replay. The fitting script uses only the design subset. It does not reconstruct historical FT availability times. Published results are conditional on the FT coverage at build time and can change when outcomes become available.

Starting 2026-12-25, an offline step after the existing collector stores an OU-P2 receipt including skips in data/normalized/ou_market_observations.jsonl. The primary scanner and its snapshots remain unchanged. Both jobs preserve original publication behavior when this optional step fails. The initial forward window ends 2027-03-31. Subsequent monitoring stays separate. New forward entries require a matching receipt, including version, side, quote, estimates and all diagnostic signals. No offline reconstruction of missing forward tickets. Conflicting identities or FT scores cannot settle. Forward data must never be used to change the frozen coefficients or thresholds. New hypotheses require new versions and new unseen periods.

## Price logic

* Only pre-match main lines at the same source and fixture identity. Stop at the first scan 30–240 minutes before kickoff even when the price fails. Compare only earlier prices. No replacement if subsequent quotes are better.
* Use the reciprocal-price share on the actual O/U line as the reference share of resolved stake. For an Over outcome define W as won stake and R as stake resolved, excluding refunds. Fit the ridge adjustment to W minus R times reference share, with exposure-weighted Gram matrix and fixed penalty 500. Features include the simultaneous 1X2 book, AH, O/U, margin, movement and line structure. Do not treat the share as hit probability.
* Convert the adjusted share back to five outcomes using the fraction refunded and half-result frequencies of the exact line in the design sample. Estimated WR equals won stake plus half of the half-win probability. Stressed EV equals won stake times (decimal odds minus 0.02) minus resolved stake. These estimates are not validated probabilities.
* Minimum design support 150 on the line, O/U overround 0–4.5%, odds 1.80–2.20, predicted WR at least 52% and stressed EV at least 1%. At most five simulated selections per football day, by observation time then estimated EV then ID. The eleven comparison rules are uncapped and can overlap. The simulation includes flat one-unit settlement at the original quote and a sensitivity check at 0.02 worse odds.
* Block bootstrap and one-sided sign flips use whole football days with 1,999 replicates. Apply Benjamini–Hochberg to November across all twelve diagnostics. These are exploratory tests. The reported screen is only a subset of the existing full production constraints. Never promote from this report. League and season stability, truly new observations and executable closing prices remain required. The last available same-line scan comparison is only a proxy.

## Data and verification

Supplementary prices are allow-listed, active, two-sided or complete three-way prices. They never repair an ambiguous primary quote. Side timestamps denote changes, not polling time. Recovered October reference prices must match the exact ID, kickoff, observed time and main O/U line and prices. Raw payloads are never exported. The daily view loads a small index and a day file from one build. The previous full dataset is available at `?classic=1`.

To reproduce the original coefficients use the base data at c32f6b2a with this code and run `PYTHONPATH=src python scripts/fit_ou_market.py`. It only prints the result. The collector and Pages import static coefficients and never refit. Rebuild reports in a temporary checkout with `PYTHONPATH=src python -m odds_scanner.dashboard_ft_refresh`, followed by `PYTHONPATH=src python -m odds_scanner.ou_market_report`. Run `python -m pytest -q` with development dependencies. Review the published market index, day receipts and known sample fixture after deployment.
