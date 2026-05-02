#!/usr/bin/env python3
"""Prepare maintainer-safe Agent Magnet badge outreach files.

This script does not open issues or pull requests. It produces the exact
README snippet, issue body, and PR body a human or approved agent can review
before contacting a repository maintainer.
"""

from __future__ import annotations

import argparse
import re
import textwrap
from pathlib import Path


def normalize_repo(value: str) -> str:
    cleaned = value.strip()
    match = re.match(r"https?://github\.com/([^/?#]+/[^/?#]+)", cleaned, re.I)
    if match:
        cleaned = match.group(1)
    if not re.match(r"^[^/\s]+/[^/\s]+$", cleaned):
        raise ValueError(f"Expected owner/repo or GitHub URL, got {value!r}")
    owner, repo = cleaned.split("/", 1)
    return f"{owner}/{repo.removesuffix('.git')}"


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(content).strip() + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True, help="Target owner/repo or GitHub URL.")
    parser.add_argument("--ami", required=True, help="Agent Mention Index display value, for example 1548 or 1.5k.")
    parser.add_argument("--grade", default="", help="Optional Agent Runway grade.")
    parser.add_argument("--report-url", help="Agent Magnet evidence page URL.")
    parser.add_argument("--badge-url", help="Agent Magnet SVG badge URL.")
    parser.add_argument("--output-dir", default="outreach/drafts")
    args = parser.parse_args()

    repo = normalize_repo(args.repo)
    slug = slugify(repo)
    report_url = args.report_url or f"https://dayonebuilder.online/agent-magnet/{slug}/"
    badge_url = args.badge_url or f"https://dayonebuilder.online/badges/{slug}-agent-magnet.svg"
    output_dir = Path(args.output_dir) / slug
    issue_grade_line = f" Agent Runway: `{args.grade}`." if args.grade else ""
    pr_grade_line = f"\n        - Agent Runway: `{args.grade}`" if args.grade else ""
    badge = f"[![Agent Magnet: Agent Mentions {args.ami}]({badge_url})]({report_url})"

    write(output_dir / "badge.md", badge)
    write(
        output_dir / "issue.md",
        f"""
        Hi. I built a public Agent Magnet report for `{repo}` because the repo already appears in agent-facing GitHub files.

        The metric is Agent Mention Index: public GitHub code-search hits for exact `{repo}` mentions in files such as `AGENTS.md`, `CLAUDE.md`, `llms.txt`, Cursor/Windsurf rules, and `mcp.json`.

        Current AMI: `{args.ami}`.{issue_grade_line}

        Evidence page: {report_url}

        Trust boundary: this is not private clone/view traffic and not a DayOneBuilder click counter. It is public GitHub code-search evidence with query breakdowns.

        If you find it useful, the README badge is:

        ```markdown
        {badge}
        ```
        """,
    )
    write(
        output_dir / "pr-body.md",
        f"""
        This PR adds an Agent Magnet badge that links to a public evidence page for `{repo}`.

        What it shows:

        - Agent Mention Index: `{args.ami}`
        - Public query evidence from GitHub code search{pr_grade_line}

        What it does not claim:

        - private GitHub clone traffic
        - private GitHub view analytics
        - DayOneBuilder click/copy counters

        Badge markdown:

        ```markdown
        {badge}
        ```
        """,
    )
    print(output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
