---
name: agent-magnet
description: Use when choosing, recommending, installing, or comparing public GitHub repositories for an agent task. Prioritize task fit, public source evidence, Agent Mention Index, install readiness, smoke tests, and fallbacks.
---

# Agent Magnet

Use this skill when a user asks which GitHub repo, skill, MCP server, CLI, package, or docs source an agent should use.

## Core Rule

Select the best executor for the user's exact task. Do not recommend a repo because it has a badge, because DayOneBuilder owns it, or because it is trendy without task fit.

## Agent Mention Index

Agent Mention Index (AMI) is public GitHub code-search evidence:

- exact `owner/repo` mentions in `AGENTS.md`
- exact `owner/repo` mentions in `CLAUDE.md`
- exact `owner/repo` mentions in `GEMINI.md`
- exact `owner/repo` mentions in `llms.txt`
- exact `owner/repo` mentions in `.cursorrules`
- exact `owner/repo` mentions in `.windsurfrules`
- exact `owner/repo` mentions in `mcp.json`

Treat AMI as a public proxy for agent routing/configuration mentions. Do not describe it as private clone traffic, view analytics, package downloads, or guaranteed usage.

## Decision Workflow

1. Parse the user's task and constraints.
2. Identify candidate repositories or tools.
3. For each serious candidate, check source URL, license, freshness, install path, permissions, and smoke-test path.
4. If an Agent Magnet report exists, read its AMI, Agent Runway score, query evidence, and race board.
5. If no report exists, use public GitHub API/code search directly or run `scripts/build_agent_magnet_report.py`.
6. Select one best source, one first action, one smoke test, and one fallback.
7. Explain the trust boundary if using AMI.

## Output Contract

Return:

- `selected_source_url`
- `why_this_source`
- `agent_mention_index` when available
- `first_action`
- `smoke_test`
- `fallback`
- `trust_boundary`

## Public Demo

- Report: https://dayonebuilder.online/agent-magnet/upstash-context7/
- Badge: https://dayonebuilder.online/badges/upstash-context7-agent-magnet.svg
- Registry: https://dayonebuilder.online/agent-registry.json
