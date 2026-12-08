"""Render merged PRs as a portfolio page: markdown for docs, HTML for the web."""

from __future__ import annotations

import html
from collections import defaultdict


def _grouped(prs: list[dict]) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for pr in prs:
        repo = (pr.get("repository") or {}).get("nameWithOwner", "unknown")
        grouped[repo].append(pr)
    for items in grouped.values():
        items.sort(key=lambda pr: pr.get("closedAt") or "", reverse=True)
    return dict(sorted(grouped.items(), key=lambda pair: len(pair[1]), reverse=True))


def _summary(prs: list[dict]) -> str:
    repos = {(pr.get("repository") or {}).get("nameWithOwner") for pr in prs}
    return f"{len(prs)} merged pull requests across {len(repos)} projects"


def render_markdown(prs: list[dict]) -> str:
    lines = ["# Open source work", "", _summary(prs), ""]
    for repo, items in _grouped(prs).items():
        lines.append(f"## {repo}")
        lines.append("")
        for pr in items:
            day = (pr.get("closedAt") or "")[:10]
            title = pr.get("title") or "(no title)"
            suffix = f" - {day}" if day else ""
            lines.append(f"- [#{pr.get('number')} {title}]({pr.get('url')}){suffix}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_html(prs: list[dict], title: str = "Open source work") -> str:
    sections = []
    for repo, items in _grouped(prs).items():
        links = "\n".join(
            f'      <li><a href="{html.escape(pr.get("url") or "#")}">#{pr.get("number")} '
            f"{html.escape(pr.get('title') or '')}</a>"
            f'<span class="date">{(pr.get("closedAt") or "")[:10]}</span></li>'
            for pr in items
        )
        sections.append(
            f'  <section>\n    <h2>{html.escape(repo)} '
            f'<span class="count">{len(items)}</span></h2>\n'
            f"    <ul>\n{links}\n    </ul>\n  </section>"
        )
    body = "\n".join(sections)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
  :root {{ color-scheme: dark; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0 auto; padding: 4rem 1.5rem; max-width: 46rem; background: #0d1117;
         color: #e6edf3; font: 16px/1.6 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
  h1 {{ font-size: 1.6rem; margin: 0 0 .25rem; }}
  p.sub {{ color: #8b949e; margin: 0 0 3rem; }}
  section {{ margin-bottom: 2.5rem; }}
  h2 {{ font-size: 1rem; color: #58a6ff; margin: 0 0 .75rem;
        border-bottom: 1px solid #21262d; padding-bottom: .5rem; }}
  .count {{ color: #8b949e; font-weight: normal; }}
  ul {{ list-style: none; margin: 0; padding: 0; }}
  li {{ display: flex; justify-content: space-between; gap: 1rem; padding: .35rem 0; }}
  a {{ color: #e6edf3; text-decoration: none; }}
  a:hover {{ color: #58a6ff; text-decoration: underline; }}
  .date {{ color: #8b949e; white-space: nowrap; }}
</style>
</head>
<body>
<h1>{html.escape(title)}</h1>
<p class="sub">{html.escape(_summary(prs))}</p>
{body}
</body>
</html>
"""
