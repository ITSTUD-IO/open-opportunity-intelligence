# Opportunity Intelligence MVP (PR #6)

## Scope
The MVP converts deterministic technical hiring signals into **company-board research priorities**, not predicted consulting purchases. It deliberately does not claim to resolve a verified legal company entity or infer buyer intent.

### Aggregation
- Input: active normalized postings already stored by the Greenhouse collector.
- Group key: `source:board`, explicitly marked `unverified_source_board`.
- Deduplicate by posting ID, then group Greenhouse location publications by source/board/requisition. Count each role once per category and once for volume, even when its publications match multiple keywords. Retain every original posting URL and location in role evidence.
- No external enrichment or LLM calls.

### Explainable scoring v3 (0–100)

Rule version 3 and role deduplication are unchanged. Scoring v3 replaces additive category-presence and volume bonuses with role-normalized evidence. Scores are naturally bounded; there is no hard clipping of an overflowing sum. Weights below are relative importance, not fixed point contributions:

| Category | Relative weight |
|---|---:|
| Architecture | 18 |
| Cloud | 15 |
| Platform engineering | 20 |
| DevOps | 15 |
| AI engineering | 17 |
| Modernization | 20 |

For `N` observed roles, let `e[r,c]` be the strongest evidence for role `r` in category `c`: 1.0 for a title-supported (`medium`) signal, 0.5 for description-only (`low`), 0 for no signal. Multiple postings and repeated terms never add strength to the same role/category.

```text
category intensity = 75 × Σc [(weight[c] / Σweights) × Σr e[r,c] / N]
signal density     = 25 × Σr max(e[r,c] for positively weighted categories) / N
score              = round(category intensity + signal density, 2)
```

There is **no absolute volume bonus**. Scaling the same role mix up or down leaves the score unchanged. More unrelated roles dilute the observed technical-hiring focus instead of increasing priority. All-zero weights yield zero; a zero-weight category cannot contribute through density. Custom weights are relative: rescaling every weight equally has no effect, and scores from different weight configurations should not be compared as equivalent measurements.

The 75/25 split and 1.0/0.5 evidence strengths are inspectable initial heuristics, not empirically calibrated confidence probabilities. Six description-only categories on a single role score 50, rather than automatically clipping to 100. A theoretical 100 requires maximum evidence in every positively weighted category on every observed role. A small sample may still score highly: `sample_support` separately marks one, two-to-four, or at least five signal-bearing roles, without adding size-dependent points.

JSON retains category/posting counts and all evidence URLs, and adds `normalization`, `signal_role_share`, `score_components` and `sample_support`. The denominator is all deduplicated **observed source-board roles**, not verified employee count or the whole labor market. Incomplete source coverage, missing descriptions, hiring mix and unresolved roles can affect comparability. Do not mix v2 and v3 scores as if their numerical scales were equivalent. Human review and broader calibration remain necessary.

### CLI
Requires a configured PostgreSQL database with the schema and postings from the existing collector:

```bash
PYTHONPATH=. python packages/signals/opportunity.py \
  --board stripe --limit 10000 \
  --json-out out/stripe-opportunities.json \
  --markdown-out out/stripe-opportunities.md
```

The command is **read-only** against the database and creates JSON and Markdown reports locally. Do not commit generated reports containing large external job descriptions; the reports include evidence snippets (matched terms), titles, and URLs.

### Stripe validation
The regression test `tests/test_opportunity.py` uses representative **synthetic excerpts** for Stripe postings:
- Secure Devices and Professional Services yield platform, cloud, DevOps, architecture, and AI signals.
- Brand Designer and Technical Recruiter false positives are suppressed.
- Account Executive remains negative.

The live Stripe board contained 778 postings in the PR #5 validation snapshot, but that snapshot is not stored in the repository. The MVP does **not** claim to have produced a full 778-posting opportunity report without a new live collection or a stored database snapshot. Use the existing opt-in live Greenhouse workflow to verify current postings and run the CLI against its database when available.

### Next iteration
1. Resolve company identity with explicit provenance.
2. Calibrate weights with more human-reviewed companies, especially smaller employers.
3. Add time-window changes and freshness once dated snapshots are available.
4. Introduce a separate confidence/relevance dimension; never label a research score as purchase probability.
