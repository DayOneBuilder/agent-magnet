# Agent Magnet

Agent Magnet is a GitHub-native badge and skillset for agents that need to choose useful repositories before installing or rebuilding anything.

The core metric is **Agent Mention Index (AMI)**: public GitHub code-search hits for exact `owner/repo` mentions inside agent-facing files such as `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `llms.txt`, `.cursorrules`, `.windsurfrules`, and `mcp.json`.

[![Agent Magnet: Agent Mentions 1.5k](https://dayonebuilder.online/badges/upstash-context7-agent-magnet.svg)](https://dayonebuilder.online/agent-magnet/upstash-context7/)

## Why It Exists

Agents already route work through repositories, MCP servers, skills, CLI tools, and docs servers. Repo owners can see stars and forks, but they usually cannot see a public, README-sized signal of agent adoption.

AMI makes that public footprint visible without owner access. It does not claim private GitHub clone traffic, view analytics, or DayOneBuilder click counters.

## Demo

- Report: https://dayonebuilder.online/agent-magnet/upstash-context7/
- Badge: https://dayonebuilder.online/badges/upstash-context7-agent-magnet.svg
- JSON evidence: https://dayonebuilder.online/agent-magnet/upstash-context7/report.json

Current demo result for `upstash/context7`:

- Agent Mention Index: `1548`
- Agent Runway: `S`, `97/100`
- Time to agent: `45s`
- Race board peers: `modelcontextprotocol/servers`, `microsoft/playwright-mcp`

## Generate A Static Report

```bash
export GITHUB_TOKEN=...
python3 scripts/build_agent_magnet_report.py \
  --primary upstash/context7 \
  --repo upstash/context7 \
  --repo microsoft/playwright-mcp \
  --repo modelcontextprotocol/servers
```

Outputs:

- `site/agent-magnet/{owner-repo}/index.html`
- `site/agent-magnet/{owner-repo}/report.json`
- `site/badges/{owner-repo}-agent-magnet.svg`
- `site/badges/agent-magnet.svg`

## README Embed

```markdown
[![Agent Magnet: Agent Mentions 1.5k](https://dayonebuilder.online/badges/upstash-context7-agent-magnet.svg)](https://dayonebuilder.online/agent-magnet/upstash-context7/)
```

For another repo, generate its report first and use the repo-specific badge URL.

## Maintainer Outreach

Outreach is dry-run first. Generate reviewed issue/PR copy before touching another repository:

```bash
python3 scripts/prepare_badge_outreach.py \
  --repo upstash/context7 \
  --ami 1.5k \
  --grade S \
  --report-url https://dayonebuilder.online/agent-magnet/upstash-context7/ \
  --badge-url https://dayonebuilder.online/badges/upstash-context7-agent-magnet.svg
```

See [`outreach/README.md`](outreach/README.md). Agents should not mass-file badge PRs; each target needs repo-specific evidence and a clear maintainer benefit.

## Agent Skill

Install or copy [`skills/agent-magnet/SKILL.md`](skills/agent-magnet/SKILL.md) into an agent runtime when you want repository recommendations to follow the Agent Magnet rule:

1. Match the user task first.
2. Prefer public source evidence over marketing copy.
3. Check AMI as a public proxy for agent routing.
4. Check Agent Runway for install readiness.
5. Return one source URL, one first action, one smoke test, and one fallback.

## Trust Boundary

AMI is a useful public proxy, not a complete traffic number. A high AMI means public agent-facing files mention a repo often. It does not prove private installs, private agent usage, package downloads, or GitHub traffic analytics.
