"""Frozen v2 detector for reproducible historical comparisons only.

The guarded=False switch reconstructs v1 without mutating module globals.
Do not use this module for current signal generation.
"""
from __future__ import annotations

import argparse
import json
import re
from html.parser import HTMLParser
from html import unescape
from collections import defaultdict
from datetime import datetime, timezone

# Keep rules small, inspectable and versioned. Patterns use word boundaries to
# avoid e.g. 'ai' matching 'maintain' or 'cloud' matching 'cloudy'.
RULE_VERSION = "2"
RULES = {
    "platform_engineering": (r"platform engineer(?:ing)?", r"internal developer platform", r"developer experience", r"\bbackstage\b"),
    "cloud": (r"\bcloud\b", r"\baws\b", r"\bazure\b", r"\bgcp\b", r"google cloud", r"\bkubernetes\b"),
    "devops": (r"\bdevops\b", r"\bsre\b", r"site reliability", r"\bterraform\b", r"\bci/cd\b", r"\bgitops\b"),
    "modernization": (r"moderni[sz]", r"legacy migration", r"replatform", r"mainframe", r"application migration"),
    "architecture": (r"solution architect", r"software architect", r"enterprise architect", r"\barchitecture\b"),
    "ai_engineering": (r"machine learning engineer", r"\bmlops\b", r"\bllm\b", r"generative ai", r"\bai engineer(?:ing)?\b"),
}
COMPILED = {category: tuple(re.compile(r"(?<!\w)" + p + r"(?!\w)", re.I) for p in patterns)
            for category, patterns in RULES.items()}

# Conservative context guards: weak generic keywords in non-engineering roles
# are insufficient on their own. Strong category-specific terms still count.
DESIGN_ROLE = re.compile(r"\b(?:brand|graphic|visual|creative|product|marketing)\s+design(?:er)?\b|\bdesigner\b", re.I)
RECRUITING_ROLE = re.compile(r"\b(?:recruit(?:er|ing|ment)?|talent acquisition|sourcer)\b", re.I)
CLOUD_STRONG = re.compile(r"\b(?:aws|azure|gcp|kubernetes)\b|google cloud", re.I)
ARCHITECTURE_STRONG = re.compile(r"\b(?:solution|software|enterprise)\s+architects?\b", re.I)


def suppress_weak_match(category: str, title: str, matches: list[dict], fields: dict) -> bool:
    """Suppress only ambiguous matches in roles known to cause false positives.

    Strong technical evidence survives the guard; title is used for role
    context, not an exact-job blacklist. This is a heuristic, not a verdict.
    """
    if category == "cloud" and DESIGN_ROLE.search(title):
        return not CLOUD_STRONG.search(fields["title"] + " " + fields["description"])
    if category == "architecture" and RECRUITING_ROLE.search(title):
        return not ARCHITECTURE_STRONG.search(fields["title"] + " " + fields["description"])
    return False


class _VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        elif tag in ("p", "div", "li", "br", "h1", "h2", "h3"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = max(0, self.hidden - 1)
        elif tag in ("p", "div", "li", "h1", "h2", "h3"):
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def visible_text(value: str) -> str:
    parser = _VisibleText()
    parser.feed(value)
    return unescape(" ".join(parser.parts))


def detect(job: dict, *, guarded: bool = True) -> list[dict]:
    """Return signals based on title and explicit description only.

    Greenhouse's default jobs endpoint may omit descriptions. Do not search
    arbitrary raw JSON: metadata can contain unrelated terms.
    """
    title = job.get("title") or ""
    raw = job.get("raw") or {}
    description = job.get("description") or ((raw.get("content") or raw.get("description")) if isinstance(raw, dict) else "") or ""
    fields = {"title": title, "description": visible_text(description) if isinstance(description, str) else ""}
    results = []
    for category, patterns in COMPILED.items():
        matches = []
        for field, value in fields.items():
            if not isinstance(value, str):
                continue
            for pattern in patterns:
                match = pattern.search(value)
                if match:
                    matches.append({"field": field, "term": match.group(0)})
        if matches and (not guarded or not suppress_weak_match(category, title, matches, fields)):
            results.append({
                "rule_version": RULE_VERSION if guarded else "1",
                "category": category,
                "source": job["source"],
                "board": job["board"],
                "evidence_id": job["id"],
                "evidence_url": job["url"],
                "matched_terms": matches,
                "confidence": "medium" if any(m["field"] == "title" for m in matches) else "low",
                "explanation": "Keyword evidence in job posting; hiring is not confirmed consulting demand.",
            })
    return results
