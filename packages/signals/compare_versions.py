"""Compare frozen v1/v2 rules and current rules on the exact same jobs."""
from __future__ import annotations

import argparse
import json
from collections import Counter

try:
    from . import rules
    from . import legacy_rules_v2
except ImportError:
    import rules
    import legacy_rules_v2


def compare(jobs: list[dict]) -> dict:
    before = {str(j["id"]): {s["category"] for s in legacy_rules_v2.detect(j, guarded=False)} for j in jobs}
    after = {str(j["id"]): {s["category"] for s in legacy_rules_v2.detect(j)} for j in jobs}
    current = {str(j["id"]): {s["category"] for s in rules.detect(j)} for j in jobs}
    by_id = {str(j["id"]): j for j in jobs}
    removed = []
    added = []
    for job_id in sorted(before):
        job = by_id[job_id]
        for category in sorted(before[job_id] - after[job_id]):
            removed.append({"id": job_id, "title": job.get("title"), "url": job.get("url"), "category": category})
        for category in sorted(after[job_id] - before[job_id]):
            added.append({"id": job_id, "title": job.get("title"), "url": job.get("url"), "category": category})
    return {
        "method": "same_snapshot_frozen_v1_v2_vs_current",
        "current_rule_version": rules.RULE_VERSION,
        "postings_analyzed": len(jobs),
        "postings_with_signals_v1": sum(bool(v) for v in before.values()),
        "postings_with_signals_v2": sum(bool(v) for v in after.values()),
        "category_counts_v1": dict(sorted(Counter(c for cats in before.values() for c in cats).items())),
        "category_counts_v2": dict(sorted(Counter(c for cats in after.values() for c in cats).items())),
        "removed_signals": removed,
        "added_signals": added,
        "postings_with_signals_current": sum(bool(v) for v in current.values()),
        "category_counts_current": dict(sorted(Counter(c for cats in current.values() for c in cats).items())),
        "removed_since_v2": [{"id": job_id, "category": category} for job_id in sorted(after) for category in sorted(after[job_id] - current[job_id])],
        "added_since_v2": [{"id": job_id, "category": category} for job_id in sorted(after) for category in sorted(current[job_id] - after[job_id])],
        "review_required": "Inspect every removed signal for unintended loss; no population-wide accuracy claim.",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", required=True, help="JSON file containing a list of normalized jobs")
    args = parser.parse_args()
    with open(args.json, encoding="utf-8") as f:
        jobs = json.load(f)
    print(json.dumps(compare(jobs), ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
