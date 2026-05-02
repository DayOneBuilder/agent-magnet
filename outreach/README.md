# Maintainer Outreach

Agent Magnet outreach must be useful, specific, and reviewable before it touches another repository.

Do not open issues or pull requests for repos without:

- a generated repo-specific Agent Magnet report
- a real AMI value from public GitHub code search
- a badge that links to query evidence
- a concise trust boundary explaining that AMI is not private GitHub traffic
- a reason the repo owner would care

Prepare draft files:

```bash
python3 scripts/prepare_badge_outreach.py \
  --repo upstash/context7 \
  --ami 1.5k \
  --grade S \
  --report-url https://dayonebuilder.online/agent-magnet/upstash-context7/ \
  --badge-url https://dayonebuilder.online/badges/upstash-context7-agent-magnet.svg
```

The script writes:

- `badge.md`
- `issue.md`
- `pr-body.md`

Opening issues and PRs is a separate approval step. Agents should not mass-file badge PRs.
