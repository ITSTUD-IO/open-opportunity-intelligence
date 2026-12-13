# Rule-based engineering signals (E3 vertical slice)

Run against a **persistent, explicitly populated** PostgreSQL database:

```bash
DATABASE_URL=postgresql://... python packages/signals/rules.py --board VERIFIED_BOARD --limit 1000
```

This command is read-only and prints JSON. It does **not** fetch job boards, run a market scan, create permanent signals, or schedule any activity. The ephemeral GitHub Actions database from the previous live test is gone after the run.

Categories: platform engineering, cloud, DevOps/SRE, modernization, architecture, and AI engineering. Rules match title and explicit description, never unrelated metadata. Output includes evidence posting ID/URL, matching field and term, rule version, confidence heuristic and provisional grouping by source + board. A title match is medium confidence; a description-only match is low confidence. Neither is evidence of consulting purchasing intent.

## Rule version 3

URLs (including bare domains and email addresses) are removed before matching. Descriptive hyperlink labels remain usable evidence. Escaped Greenhouse HTML is decoded before extracting visible text. Recognized company/benefit sections are excluded; tasks and requirements remain. Unknown sections are retained rather than silently discarded.

Each accepted term includes its sentence/block `context` and `section`. Explicit buyer, marketplace, campaign and sales-audience references are suppressed. Non-engineering commercial roles additionally require an implementation verb in the matched context; engineering, solutions and product roles are not blanket-excluded. These are conservative English-language heuristics, not semantic classification or proof of internal investment. Unlabelled boilerplate, negation, unusual headings and German-language phrasing remain limitations. The existing six-category taxonomy and weights are unchanged.

Counts distinguish postings from roles. Greenhouse postings with the same positive `raw.internal_job_id` are one source/board-scoped role; all posting IDs, evidence URLs and locations survive. Other sources and missing/invalid requisitions fall back to posting IDs. Equal titles alone never merge roles. `categories` in summaries and `category_counts` in opportunity profiles count roles; opportunity profiles also expose `posting_category_counts`. Scoring v3 normalizes evidence over observed roles rather than awarding a volume bonus; see `opportunity-intelligence-mvp.md` for the formula.

Historical comparisons use the frozen `legacy_rules_v2.py` baseline rather than reconstructing v2 from current rules. `compare_versions.py` preserves its v1/v2 fields and adds current-version counts and changes since v2. No live collection is required for snapshot replay.

**Limitations:** The Greenhouse collector now requests the public jobs API with `content=true`, retaining the `content` HTML field in raw data; the signal engine extracts visible text and ignores markup and script/style blocks. Actual live content coverage still needs validation. Source board identity is not verified as a canonical company, and rule precision/recall have not been evaluated on reviewed postings. Group counts are not an opportunity ranking. Review false positives and add curated fixtures before LLM hypotheses or scoring.
