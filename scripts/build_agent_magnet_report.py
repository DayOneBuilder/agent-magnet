#!/usr/bin/env python3
"""Build static Agent Magnet reports from public GitHub signals.

This is intentionally serverless: it fetches public GitHub API/search data once
and writes static HTML/JSON/SVG assets that can live on GitHub Pages.
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import math
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
GITHUB_API = "https://api.github.com"
AGENT_FILENAMES = ["AGENTS.md", "CLAUDE.md", "GEMINI.md", "llms.txt", ".cursorrules", ".windsurfrules", "mcp.json"]


def iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def github_headers(accept: str = "application/vnd.github+json") -> dict[str, str]:
    headers = {
        "Accept": accept,
        "User-Agent": "DayOneBuilder-Agent-Magnet/0.2",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def request_json_with_headers(
    url: str,
    *,
    accept: str = "application/vnd.github+json",
    retries: int = 0,
) -> tuple[Any, Any]:
    request = urllib.request.Request(url, headers=github_headers(accept))
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=25) as response:
                return json.loads(response.read().decode("utf-8")), response.headers
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:600]
            rate_limited = exc.code in {403, 429} and (
                "rate limit" in body.lower() or exc.headers.get("X-RateLimit-Remaining") == "0"
            )
            if rate_limited and attempt < retries:
                reset_at = exc.headers.get("X-RateLimit-Reset")
                try:
                    wait_seconds = max(5, min(75, int(reset_at or "0") - int(time.time()) + 2))
                except ValueError:
                    wait_seconds = 60
                time.sleep(wait_seconds)
                continue
            raise RuntimeError(f"GitHub API {exc.code} for {url}: {body}") from exc
    raise RuntimeError(f"GitHub API failed for {url}")


def request_json(url: str, *, accept: str = "application/vnd.github+json") -> Any:
    data, _headers = request_json_with_headers(url, accept=accept)
    return data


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
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-")[:80] or "repo"


def int_field(data: dict[str, Any], key: str) -> int:
    try:
        return int(data.get(key) or 0)
    except (TypeError, ValueError):
        return 0


def format_count(value: int) -> str:
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}m".replace(".0m", "m")
    if value >= 1_000:
        return f"{value / 1_000:.1f}k".replace(".0k", "k")
    return str(value)


def short_text(value: Any, limit: int) -> str:
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 3)].rstrip() + "..."


def esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def fetch_readme(full_name: str) -> str:
    try:
        payload = request_json(f"{GITHUB_API}/repos/{full_name}/readme")
    except RuntimeError:
        return ""
    content = str(payload.get("content") or "")
    if not content:
        return ""
    try:
        return base64.b64decode(content).decode("utf-8", errors="replace")
    except Exception:
        return ""


def fetch_root_files(full_name: str) -> set[str]:
    try:
        payload = request_json(f"{GITHUB_API}/repos/{full_name}/contents")
    except RuntimeError:
        return set()
    if not isinstance(payload, list):
        return set()
    return {str(item.get("name") or "").lower() for item in payload if item.get("name")}


def code_search_total(query: str) -> dict[str, Any]:
    url = f"{GITHUB_API}/search/code?q={urllib.parse.quote(query)}&per_page=1"
    data, headers = request_json_with_headers(url, retries=2)
    return {
        "query": query,
        "total_count": int(data.get("total_count") or 0),
        "incomplete_results": bool(data.get("incomplete_results")),
        "rate_limit_remaining": headers.get("X-RateLimit-Remaining"),
    }


def agent_mention_breakdown(full_name: str) -> dict[str, Any]:
    breakdown = []
    total = 0
    errors = []
    for filename in AGENT_FILENAMES:
        query = f'"{full_name}" filename:{filename}'
        try:
            row = code_search_total(query)
            breakdown.append(row)
            total += int(row["total_count"])
        except Exception as exc:
            errors.append({"query": query, "error": str(exc)})
    return {
        "agent_mention_index": total,
        "breakdown": breakdown,
        "errors": errors,
        "definition": "Sum of public GitHub code-search hits for owner/repo in agent-facing files such as AGENTS.md, CLAUDE.md, GEMINI.md, llms.txt, Cursor/Windsurf rules, and MCP configs.",
        "trust_note": "This is public evidence of agent routing/configuration mentions, not private GitHub clone/view traffic.",
    }


def release_downloads(full_name: str) -> dict[str, Any]:
    try:
        releases = request_json(f"{GITHUB_API}/repos/{full_name}/releases?per_page=10")
    except RuntimeError as exc:
        return {"release_asset_downloads": 0, "error": str(exc)}
    total = 0
    release_count = 0
    if isinstance(releases, list):
        for release in releases:
            release_count += 1
            for asset in release.get("assets") or []:
                total += int_field(asset, "download_count")
    return {"release_asset_downloads": total, "recent_release_count": release_count}


def pushed_days(repo: dict[str, Any]) -> int | None:
    pushed_at = str(repo.get("pushed_at") or "")
    if not pushed_at:
        return None
    try:
        pushed = datetime.fromisoformat(pushed_at.replace("Z", "+00:00"))
    except ValueError:
        return None
    return max(0, (datetime.now(timezone.utc) - pushed).days)


def command_count(readme: str) -> int:
    patterns = [
        r"\bnpm\s+install\b",
        r"\bnpx\b",
        r"\bpipx?\s+install\b",
        r"\buvx\b",
        r"\bdocker\s+run\b",
        r"\bdocker\s+compose\b",
        r"\bgo\s+install\b",
        r"\bcargo\s+install\b",
        r"\bgit\s+clone\b",
        r"\bpnpm\s+(add|install|dlx)\b",
        r"\byarn\s+(add|install|dlx)\b",
    ]
    return sum(len(re.findall(pattern, readme, flags=re.I)) for pattern in patterns)


def smoke_test_count(readme: str) -> int:
    patterns = [r"\btest\b", r"\bsmoke\b", r"\bexample\b", r"\bquickstart\b", r"\bgetting started\b"]
    return sum(1 for pattern in patterns if re.search(pattern, readme, flags=re.I))


def estimate_tta_seconds(readme: str, root_files: set[str]) -> int:
    commands = command_count(readme)
    if re.search(r"\b(npx|uvx|pipx|docker\s+run)\b", readme, flags=re.I):
        return 45 if smoke_test_count(readme) else 75
    if commands >= 2:
        return 90
    if {"package.json", "pyproject.toml", "dockerfile", "go.mod", "cargo.toml"} & root_files:
        return 150
    return 240


def grade(score: int) -> str:
    if score >= 90:
        return "S"
    if score >= 80:
        return "A"
    if score >= 65:
        return "B"
    if score >= 50:
        return "C"
    return "D"


def score_report(repo: dict[str, Any], mentions: dict[str, Any], readme: str, root_files: set[str]) -> dict[str, Any]:
    stars = int_field(repo, "stargazers_count")
    forks = int_field(repo, "forks_count") or int_field(repo, "network_count")
    subscribers = int_field(repo, "subscribers_count")
    days = pushed_days(repo)
    license_info = repo.get("license") or {}
    license_id = str(license_info.get("spdx_id") or license_info.get("name") or "none")
    tta = estimate_tta_seconds(readme, root_files)
    mention_count = int(mentions.get("agent_mention_index") or 0)
    commands = command_count(readme)
    smoke_tests = smoke_test_count(readme)
    demand_points = min(20, math.log10(stars + forks + subscribers + 1) * 4.5)
    mention_points = min(35, math.log10(mention_count + 1) * 18)
    tta_points = max(0, 20 - (tta / 15))
    trust_points = 0
    trust_points += 8 if license_id and license_id != "none" and license_id != "NOASSERTION" else 0
    trust_points += 7 if days is not None and days <= 30 else 3 if days is not None and days <= 180 else 0
    trust_points += 5 if smoke_tests else 0
    trust_points += 5 if root_files & {".github", "security.md", "code_of_conduct.md", "contributing.md"} else 0
    score = round(min(100, demand_points + mention_points + tta_points + trust_points))
    return {
        "agent_runway_score": score,
        "agent_runway_grade": grade(score),
        "agent_mention_index": mention_count,
        "estimated_time_to_agent_seconds": tta,
        "score_inputs": {
            "stars": stars,
            "forks": forks,
            "subscribers_count": subscribers,
            "pushed_at": repo.get("pushed_at"),
            "pushed_days": days,
            "license": license_id,
            "readme_install_command_hits": commands,
            "readme_smoke_signal_hits": smoke_tests,
            "root_files_seen": sorted(root_files)[:80],
            "release_downloads": release_downloads(str(repo.get("full_name") or "")),
        },
        "score_breakdown": {
            "demand_points": round(demand_points, 1),
            "agent_mention_points": round(mention_points, 1),
            "time_to_agent_points": round(tta_points, 1),
            "trust_points": round(trust_points, 1),
        },
    }


def build_report(full_name: str) -> dict[str, Any]:
    repo = request_json(f"{GITHUB_API}/repos/{full_name}")
    readme = fetch_readme(full_name)
    root_files = fetch_root_files(full_name)
    mentions = agent_mention_breakdown(full_name)
    score = score_report(repo, mentions, readme, root_files)
    return {
        "generated_at": iso_now(),
        "repo": full_name,
        "repo_url": f"https://github.com/{full_name}",
        "description": repo.get("description"),
        "source": "github_public_api_and_github_code_search",
        "metric": {
            "name": "Agent Mention Index",
            "short_name": "AMI",
            "value": mentions.get("agent_mention_index"),
            "why_it_matters": "Agent-facing repo mentions are a public proxy for whether coding agents and agent workspaces already route to this project.",
        },
        "agent_mentions": mentions,
        **score,
    }


def svg_badge(report: dict[str, Any]) -> str:
    repo = short_text(report["repo"], 34)
    mentions = int(report.get("agent_mention_index") or 0)
    score = int(report.get("agent_runway_score") or 0)
    grade_value = report.get("agent_runway_grade") or "?"
    tta = int(report.get("estimated_time_to_agent_seconds") or 0)
    stars = int(((report.get("score_inputs") or {}).get("stars")) or 0)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="760" height="220" viewBox="0 0 760 220" role="img" aria-labelledby="title desc">
  <title id="title">Agent Magnet report for {esc(repo)}</title>
  <desc id="desc">Agent Mention Index from public GitHub code search plus agent runway score from public repo signals.</desc>
  <defs>
    <linearGradient id="track" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#090b10"/>
      <stop offset="52%" stop-color="#10213b"/>
      <stop offset="100%" stop-color="#0f2f26"/>
    </linearGradient>
  </defs>
  <rect width="760" height="220" rx="14" fill="url(#track)"/>
  <rect x="1" y="1" width="758" height="218" rx="13" fill="none" stroke="#ffffff" stroke-opacity=".16"/>
  <text x="28" y="36" fill="#9ff6cf" font-family="Inter, ui-sans-serif, system-ui" font-size="13" font-weight="800">AGENT MAGNET / PUBLIC GITHUB CODE SEARCH</text>
  <text x="28" y="78" fill="#f8fafc" font-family="Inter, ui-sans-serif, system-ui" font-size="38" font-weight="850">Agent Mentions {format_count(mentions)}</text>
  <text x="610" y="72" fill="#f8fafc" font-family="Inter, ui-sans-serif, system-ui" font-size="48" font-weight="900" text-anchor="middle">{esc(grade_value)}</text>
  <text x="610" y="94" fill="#a8bdd2" font-family="Inter, ui-sans-serif, system-ui" font-size="12" font-weight="700" text-anchor="middle">RUNWAY {score}/100</text>
  <text x="28" y="102" fill="#a8bdd2" font-family="Inter, ui-sans-serif, system-ui" font-size="13">{esc(repo)}</text>
  <g transform="translate(28 128)">
    <rect width="160" height="54" rx="9" fill="#ffffff" fill-opacity=".08" stroke="#ffffff" stroke-opacity=".13"/>
    <text x="14" y="24" fill="#f8fafc" font-size="19" font-weight="800">{format_count(mentions)}</text>
    <text x="14" y="41" fill="#9ca9b8" font-size="11" font-weight="700">agent-file hits</text>
  </g>
  <g transform="translate(204 128)">
    <rect width="160" height="54" rx="9" fill="#ffffff" fill-opacity=".08" stroke="#ffffff" stroke-opacity=".13"/>
    <text x="14" y="24" fill="#f8fafc" font-size="19" font-weight="800">{tta}s</text>
    <text x="14" y="41" fill="#9ca9b8" font-size="11" font-weight="700">time to agent</text>
  </g>
  <g transform="translate(380 128)">
    <rect width="160" height="54" rx="9" fill="#ffffff" fill-opacity=".08" stroke="#ffffff" stroke-opacity=".13"/>
    <text x="14" y="24" fill="#f8fafc" font-size="19" font-weight="800">{format_count(stars)}</text>
    <text x="14" y="41" fill="#9ca9b8" font-size="11" font-weight="700">stars</text>
  </g>
  <g transform="translate(556 128)">
    <rect width="160" height="54" rx="9" fill="#ffffff" fill-opacity=".08" stroke="#ffffff" stroke-opacity=".13"/>
    <text x="14" y="24" fill="#f8fafc" font-size="19" font-weight="800">public</text>
    <text x="14" y="41" fill="#9ca9b8" font-size="11" font-weight="700">no owner access</text>
  </g>
</svg>
"""


def badge_markdown(report: dict[str, Any]) -> str:
    slug = slugify(report["repo"])
    return (
        f"[![Agent Magnet: Agent Mentions {format_count(int(report.get('agent_mention_index') or 0))}]"
        f"(https://dayonebuilder.online/badges/{slug}-agent-magnet.svg)]"
        f"(https://dayonebuilder.online/agent-magnet/{slug}/)"
    )


def render_html(report: dict[str, Any], leaderboard: list[dict[str, Any]]) -> str:
    rows = "\n".join(
        f"<tr><td>{index}</td><td><a href=\"https://github.com/{esc(row['repo'])}\">{esc(row['repo'])}</a></td><td>{format_count(int(row.get('agent_mention_index') or 0))}</td><td>{esc(row.get('agent_runway_grade'))}</td><td>{int(row.get('estimated_time_to_agent_seconds') or 0)}s</td></tr>"
        for index, row in enumerate(sorted(leaderboard, key=lambda item: int(item.get("agent_mention_index") or 0), reverse=True), 1)
    )
    breakdown = "\n".join(
        f"<li><code>{esc(row.get('query'))}</code><strong>{format_count(int(row.get('total_count') or 0))}</strong></li>"
        for row in (report.get("agent_mentions") or {}).get("breakdown") or []
    )
    badge_url = f"/badges/{slugify(report['repo'])}-agent-magnet.svg"
    markdown = badge_markdown(report)
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Agent Magnet report for {esc(report['repo'])}</title>
    <meta name="description" content="Agent Mention Index and Agent Runway report for {esc(report['repo'])} from public GitHub signals." />
    <script async src="https://www.googletagmanager.com/gtag/js?id=G-KQMLYS3VVE"></script>
    <script>
      window.dataLayer = window.dataLayer || [];
      function gtag() {{ dataLayer.push(arguments); }}
      gtag("js", new Date());
      gtag("config", "G-KQMLYS3VVE");
    </script>
    <style>
      :root {{ color-scheme: dark; --bg:#08090a; --surface:#0d1014; --line:rgba(255,255,255,.12); --ink:#f8fafc; --text:#cbd5df; --muted:#87909d; --green:#34d399; --blue:#7dd3fc; }}
      * {{ box-sizing:border-box; }}
      body {{ margin:0; background:var(--bg); color:var(--text); font:15px/1.55 Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, sans-serif; }}
      a {{ color:var(--blue); text-decoration:none; }}
      .wrap {{ width:min(calc(100% - 32px), 1120px); margin:0 auto; }}
      nav {{ display:flex; justify-content:space-between; gap:16px; padding:18px 0; border-bottom:1px solid var(--line); }}
      nav a:first-child {{ color:var(--ink); font-weight:800; }}
      main {{ padding:38px 0 52px; }}
      .eyebrow {{ color:var(--green); font-size:12px; font-weight:850; text-transform:uppercase; letter-spacing:.08em; }}
      h1 {{ margin:12px 0 0; color:var(--ink); font-size:clamp(2.2rem, 6vw, 4.5rem); line-height:1.02; max-width:12ch; }}
      .lead {{ margin-top:16px; max-width:72ch; color:#dce2e8; font-size:1.04rem; }}
      .badge {{ margin-top:24px; width:100%; max-width:760px; border:1px solid var(--line); border-radius:14px; overflow:hidden; }}
      .grid {{ display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:10px; margin-top:20px; }}
      .card {{ border:1px solid var(--line); border-radius:8px; background:var(--surface); padding:14px; }}
      .card strong {{ display:block; color:var(--ink); font-size:1.45rem; }}
      .section {{ margin-top:32px; }}
      pre {{ margin:12px 0 0; padding:12px; border:1px dashed var(--line); border-radius:8px; background:var(--surface); color:#e5edf6; white-space:pre-wrap; overflow-wrap:anywhere; }}
      table {{ width:100%; border-collapse:collapse; overflow:hidden; border:1px solid var(--line); border-radius:8px; }}
      th,td {{ padding:11px 12px; border-bottom:1px solid var(--line); text-align:left; }}
      th {{ color:var(--ink); font-size:12px; text-transform:uppercase; letter-spacing:.06em; }}
      code {{ overflow-wrap:anywhere; }}
      ul {{ list-style:none; padding:0; margin:12px 0 0; display:grid; gap:8px; }}
      li {{ display:flex; justify-content:space-between; gap:12px; padding:10px 12px; border:1px solid var(--line); border-radius:8px; background:var(--surface); }}
      @media(max-width:760px) {{ .grid {{ grid-template-columns:1fr 1fr; }} li {{ flex-direction:column; }} }}
    </style>
  </head>
  <body>
    <div class="wrap">
      <nav><a href="/">DayOneBuilder</a><span><a href="/repo/">Repo Report</a> / <a href="/agent-actions.json">Actions</a></span></nav>
      <main>
        <span class="eyebrow">Agent traffic race</span>
        <h1>{esc(report['repo'])}</h1>
        <p class="lead">Agent Mention Index counts public GitHub code-search hits for this repo inside agent-facing files. It is not private clone/view traffic; it is the public footprint of agent workspaces already routing to the project.</p>
        <img class="badge" src="{esc(badge_url)}" alt="Agent Magnet badge for {esc(report['repo'])}" />
        <div class="grid">
          <article class="card"><strong>{format_count(int(report.get('agent_mention_index') or 0))}</strong><span>Agent Mention Index</span></article>
          <article class="card"><strong>{esc(report.get('agent_runway_grade'))}</strong><span>Agent Runway</span></article>
          <article class="card"><strong>{int(report.get('estimated_time_to_agent_seconds') or 0)}s</strong><span>Time to agent</span></article>
          <article class="card"><strong>{format_count(int((report.get('score_inputs') or {}).get('stars') or 0))}</strong><span>GitHub stars</span></article>
        </div>
        <section class="section">
          <span class="eyebrow">README embed</span>
          <pre>{esc(markdown)}</pre>
        </section>
        <section class="section">
          <span class="eyebrow">Query evidence</span>
          <ul>{breakdown}</ul>
        </section>
        <section class="section">
          <span class="eyebrow">Race board</span>
          <table><thead><tr><th>#</th><th>Repo</th><th>Agent Mentions</th><th>Runway</th><th>TTA</th></tr></thead><tbody>{rows}</tbody></table>
        </section>
      </main>
    </div>
  </body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", action="append", required=True, help="owner/repo or GitHub URL. Repeat for leaderboard peers.")
    parser.add_argument("--primary", help="Primary repo for the generated detail page.")
    parser.add_argument("--site", default=str(SITE))
    parser.add_argument("--alias-badge", default="agent-magnet.svg", help="Optional generic badge filename to write for the primary report.")
    args = parser.parse_args()

    site = Path(args.site)
    repos = [normalize_repo(repo) for repo in args.repo]
    primary = normalize_repo(args.primary or repos[0])
    reports = [build_report(repo) for repo in repos]
    primary_report = next((row for row in reports if row["repo"].lower() == primary.lower()), reports[0])
    report_slug = slugify(primary_report["repo"])
    report_dir = site / "agent-magnet" / report_slug
    badge_dir = site / "badges"
    report_dir.mkdir(parents=True, exist_ok=True)
    badge_dir.mkdir(parents=True, exist_ok=True)
    report_dir.joinpath("report.json").write_text(json.dumps(primary_report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    badge_svg = svg_badge(primary_report)
    badge_dir.joinpath(f"{report_slug}-agent-magnet.svg").write_text(badge_svg, encoding="utf-8")
    if args.alias_badge:
        badge_dir.joinpath(args.alias_badge).write_text(badge_svg, encoding="utf-8")
    report_dir.joinpath("index.html").write_text(render_html(primary_report, reports), encoding="utf-8")
    print(json.dumps({
        "primary": primary_report["repo"],
        "agent_mention_index": primary_report.get("agent_mention_index"),
        "agent_runway_grade": primary_report.get("agent_runway_grade"),
        "report": str(report_dir / "index.html"),
        "badge": str(badge_dir / f"{report_slug}-agent-magnet.svg"),
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
