#!/usr/bin/env python3
"""Unit tests for static Agent Magnet report generation."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "scripts" / "build_agent_magnet_report.py"

spec = importlib.util.spec_from_file_location("build_agent_magnet_report", SCRIPT_PATH)
assert spec and spec.loader
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class AgentMagnetReportTests(unittest.TestCase):
    def test_normalize_repo_accepts_urls_and_short_names(self) -> None:
        self.assertEqual(builder.normalize_repo("https://github.com/upstash/context7"), "upstash/context7")
        self.assertEqual(builder.normalize_repo("microsoft/playwright-mcp.git"), "microsoft/playwright-mcp")

    def test_estimated_time_to_agent_prefers_single_command_paths(self) -> None:
        self.assertEqual(builder.estimate_tta_seconds("Run npx example\n\nQuickstart", set()), 45)
        self.assertEqual(builder.estimate_tta_seconds("", {"package.json"}), 150)
        self.assertEqual(builder.estimate_tta_seconds("", set()), 240)

    def test_badge_uses_public_agent_mentions_not_private_counters(self) -> None:
        report = {
            "repo": "upstash/context7",
            "agent_mention_index": 1548,
            "agent_runway_score": 97,
            "agent_runway_grade": "S",
            "estimated_time_to_agent_seconds": 45,
            "score_inputs": {"stars": 54257},
        }
        svg = builder.svg_badge(report)
        self.assertIn("Agent Mentions 1.5k", svg)
        self.assertIn("PUBLIC GITHUB CODE SEARCH", svg)
        self.assertIn("no owner access", svg)
        self.assertNotIn("Agent Pull", svg)
        self.assertNotIn("clicks", svg)
        self.assertNotIn("copies", svg)

    def test_badge_markdown_links_badge_to_evidence_page(self) -> None:
        markdown = builder.badge_markdown({"repo": "upstash/context7", "agent_mention_index": 1548})
        self.assertIn("badges/upstash-context7-agent-magnet.svg", markdown)
        self.assertIn("agent-magnet/upstash-context7/", markdown)


if __name__ == "__main__":
    unittest.main()
