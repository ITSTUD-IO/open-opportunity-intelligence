"""Explainable company-level research prioritization from technical hiring signals.

Scores indicate *research priority*, never probability of purchasing consulting.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

try:
    from .rules import detect, RULE_VERSION
    from .roles import group_roles
except ImportError:
    from rules import detect, RULE_VERSION
    from roles import group_roles

SCORING_VERSION = "3"
WEIGHTS = {
    "architecture": 18,
    "cloud": 15,
    "platform_engineering": 20,
    "devops": 15,
    "ai_engineering": 17,
    "modernization": 20,
}
CATEGORY_INTENSITY_POINTS = 75
ROLE_DENSITY_POINTS = 25
EVIDENCE_STRENGTH = {"medium": 1.0, "low": 0.5}


def score_evidence(by_category: dict, role_count: int, weights: dict) -> dict:
    """Normalize evidence over observed roles; raw hiring volume earns no bonus.

    Confidence labels are deterministic evidence heuristics, not probabilities.
    Use the strongest evidence per role/category, so multiple location postings
    or repeated keywords cannot raise a role's contribution.
    """
    category_strengths = {}
    scored_roles = {}
    total_weight = sum(weights.values())
    contributions = []
    for category, evidence in sorted(by_category.items()):
        strengths = {}
        for item in evidence:
            strength = EVIDENCE_STRENGTH[item["confidence"]]
            role_id = item["role_id"]
            strengths[role_id] = max(strengths.get(role_id, 0), strength)
            if weights[category] > 0:
                scored_roles[role_id] = max(scored_roles.get(role_id, 0), strength)
        category_strengths[category] = sum(strengths.values())
        relative_weight = weights[category] / total_weight if total_weight else 0
        points = CATEGORY_INTENSITY_POINTS * relative_weight * sum(strengths.values()) / role_count
        contributions.append({"reason": "category:" + category, "points": points,
                              "role_count": len(strengths), "posting_count": len(evidence),
                              "role_equivalents": sum(strengths.values()),
                              "relative_weight": relative_weight})
    density_points = ROLE_DENSITY_POINTS * sum(scored_roles.values()) / role_count
    contributions.append({"reason": "role_signal_density", "points": density_points,
                          "role_equivalents": sum(scored_roles.values())})
    raw_score = sum(c["points"] for c in contributions)
    return {"score": round(raw_score, 2), "raw_score": round(raw_score, 6),
            "contributions": contributions,
            "score_components": {"weighted_category_intensity": raw_score - density_points,
                                 "role_signal_density": density_points},
            "normalization": {"denominator": "observed_source_board_roles", "roles": role_count,
                              "category_role_equivalents": category_strengths,
                              "signal_role_equivalents": sum(scored_roles.values()),
                              "evidence_strength": dict(EVIDENCE_STRENGTH)}}


def aggregate(jobs: list[dict], *, weights: dict[str, int] | None = None) -> list[dict]:
    """Group by source/board; count source requisitions, retaining all evidence.

    No company identity resolution or buying intent inference is attempted.
    """
    weights = dict(WEIGHTS if weights is None else weights)
    if set(weights) != set(WEIGHTS) or any(type(v) is not int or not 0 <= v <= 100 for v in weights.values()):
        raise ValueError("weights must specify each known category with integer values 0..100")
    groups = defaultdict(dict)
    for job in sorted(jobs, key=lambda j: (str(j.get("id", "")), json.dumps(j, sort_keys=True, default=str))):
        if not all(job.get(k) for k in ("source", "board", "id", "url")):
            raise ValueError("job requires source, board, id, and url")
        key = (str(job["source"]), str(job["board"]))
        groups[key].setdefault(str(job["id"]), job)  # stable representative for repeated posting IDs

    output = []
    for (source, board), unique in sorted(groups.items()):
        by_category = defaultdict(list)
        roles = group_roles(list(unique.values()))
        for role in roles:
            for job in role["postings"]:
                for signal in detect(job):
                    by_category[signal["category"]].append({
                        "role_id": role["role_id"],
                        "role_locations": role["locations"],
                        "role_posting_ids": role["posting_ids"],
                        "role_postings": role["posting_evidence"],
                        "deduplication": role["deduplication"],
                        "posting_id": str(job["id"]),
                        "title": job.get("title") or "",
                        "url": job["url"],
                        "matched_terms": signal["matched_terms"],
                        "confidence": signal["confidence"],
                    })
        if not by_category:
            continue
        categories = sorted(by_category)
        matched_ids = {x["posting_id"] for items in by_category.values() for x in items}
        matched_roles = {x["role_id"] for items in by_category.values() for x in items}
        category_roles = {category: len({x["role_id"] for x in items}) for category, items in by_category.items()}
        scoring = score_evidence(by_category, len(roles), weights)
        output.append({
            "company_key": source + ":" + board,
            "identity_status": "unverified_source_board",
            "source": source, "board": board,
            **scoring,
            "scoring_version": SCORING_VERSION,
            "rule_version": RULE_VERSION,
            "postings_analyzed": len(unique),
            "roles_analyzed": len(roles),
            "postings_with_signals": len(matched_ids),
            "roles_with_signals": len(matched_roles),
            "category_count_unit": "role",
            "category_counts": {category: category_roles[category] for category in categories},
            "posting_category_counts": {category: len(by_category[category]) for category in categories},
            "signal_role_share": len(matched_roles) / len(roles),
            "sample_support": "single_role" if len(matched_roles) == 1 else ("few_roles" if len(matched_roles) < 5 else "multiple_roles"),
            "evidence": {category: by_category[category] for category in categories},
            "interpretation": "Research priority only; no verified consulting demand or purchase probability.",
        })
    return sorted(output, key=lambda x: (-x["score"], x["company_key"]))


def markdown_report(profiles: list[dict]) -> str:
    lines = ["# Opportunity Intelligence — research priorities", "",
             "Scores are deterministic research priorities (0–100), **not** probabilities of consulting demand.",
             "Company keys are unverified source/board identifiers.", "",
             "| Company key | Score | Roles with signals | Categories |",
             "|---|---:|---:|---|"]
    for p in profiles:
        lines.append("| " + " | ".join([p["company_key"], str(p["score"]),
                     str(p["roles_with_signals"]), ", ".join(p["category_counts"])]) + " |")
    for p in profiles:
        lines.extend(["", "## " + p["company_key"], "",
                      "**Score:** " + str(p["score"]) + "/100; **identity:** " + p["identity_status"], "",
                      "**Observed roles:** " + str(p["roles_analyzed"]) + "; **signal share:** " + f'{p["signal_role_share"]:.1%}' + "; **sample support:** " + p["sample_support"],
                      "**Contributions:** " + "; ".join(c["reason"] + " +" + f'{c["points"]:.2f}' for c in p["contributions"]), ""])
        for category, evidence in p["evidence"].items():
            lines.append("### " + category)
            for e in evidence:
                terms = ", ".join(m["term"] for m in e["matched_terms"])
                lines.append("- [" + e["title"].replace("[", "").replace("]", "") + "](" + e["url"] + ") — " + terms + "; role: " + e["role_id"] + "; locations: " + ", ".join(e["role_locations"]))
        lines.append("")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only explainable hiring signal research prioritization")
    parser.add_argument("--board", help="Optional Greenhouse board filter, e.g. stripe")
    parser.add_argument("--limit", type=int, default=10000)
    parser.add_argument("--json-out", type=Path, required=True)
    parser.add_argument("--markdown-out", type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.limit <= 100000:
        parser.error("--limit must be between 1 and 100000")
    import os
    import psycopg
    if not os.environ.get("DATABASE_URL"):
        parser.error("DATABASE_URL is required")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        with conn.cursor() as cur:
            cur.execute("""SELECT id, source, board, title, url, location, raw
                           FROM job_postings WHERE active=TRUE
                           AND (%s::text IS NULL OR board=%s)
                           ORDER BY board, id LIMIT %s""",
                        (args.board, args.board, args.limit))
            jobs = [dict(zip(("id", "source", "board", "title", "url", "location", "raw"), row))
                    for row in cur.fetchall()]
    profiles = aggregate(jobs)
    result = {"generated_at": datetime.now(timezone.utc).isoformat(),
              "scoring_version": SCORING_VERSION, "postings_analyzed": len(jobs),
              "profiles": profiles}
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    args.markdown_out.write_text(markdown_report(profiles), encoding="utf-8")
    print(json.dumps({"postings_analyzed": len(jobs), "profiles": len(profiles),
                      "scores": {p["company_key"]: p["score"] for p in profiles}}, sort_keys=True))


if __name__ == "__main__":
    main()
