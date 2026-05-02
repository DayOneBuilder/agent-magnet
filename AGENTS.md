# Agent Instructions

This repository defines the Agent Magnet badge, Agent Mention Index, and an installable skill for agent-side repository selection.

When working here:

- Keep the metric honest: AMI is public GitHub code-search evidence, not private traffic.
- Do not add badge counters from DayOneBuilder telemetry until they are audited and clearly labeled.
- Prefer static GitHub Pages outputs over a required server.
- Keep the first demo strong and specific. The current proof repo is `upstash/context7`.
- Every recommendation flow should return a source URL, first action, smoke test, and fallback.

Useful commands:

```bash
python3 -m py_compile scripts/build_agent_magnet_report.py
python3 -m py_compile scripts/prepare_badge_outreach.py
python3 scripts/build_agent_magnet_report.py --primary upstash/context7 --repo upstash/context7 --repo microsoft/playwright-mcp --repo modelcontextprotocol/servers
python3 scripts/prepare_badge_outreach.py --repo upstash/context7 --ami 1.5k --grade S
```
