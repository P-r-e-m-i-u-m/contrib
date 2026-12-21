"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .agent import AgentError, model_config
from .autofix import autofix
from .claim import assess_claim, fetch_claim_data, parse_issue_ref, repo_guidelines
from .daily import build_daily, daily_picks, publish_digest
from .gh import GhError, current_user
from .portfolio import render_html, render_markdown
from .scanner import build_query, scan
from .state import Store
from .track import age_days, ci_state, draft_nudge, merged_prs, open_prs, parse_pr_ref, pr_detail


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="contrib",
        description="Find open-source work worth doing and turn it into a portfolio.",
    )
    parser.add_argument("--version", action="version", version=f"contrib {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("scan", help="find issues ranked by merge likelihood")
    p.add_argument("--label", default="good first issue")
    p.add_argument("--bounty", action="store_true", help="look for paid issues")
    p.add_argument("--language")
    p.add_argument("--min-stars", type=int, default=0)
    p.add_argument("--limit", type=int, default=30)
    p.add_argument("--text", help="extra GitHub search terms")
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--watch", action="store_true", help="save the shown issues to your watch list")

    p = sub.add_parser("claim", help="check whether an issue is already claimed")
    p.add_argument("issue", help="issue URL or owner/repo#123")
    p.add_argument("--watch", action="store_true")

    p = sub.add_parser("watch", help="see or edit the issues you track")
    p.add_argument("action", choices=["list", "remove", "check"], nargs="?", default="list")
    p.add_argument("url", nargs="?")

    p = sub.add_parser("track", help="your open PRs, CI and review state")
    p.add_argument("--limit", type=int, default=30)

    p = sub.add_parser("nudge", help="draft a follow-up for a PR that went quiet")
    p.add_argument("pr", help="PR URL or owner/repo#123")

    p = sub.add_parser("daily", help="pick today's two issues and post them as one rolling issue")
    p.add_argument("--count", type=int, default=2)
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--label", default="good first issue")
    p.add_argument("--post", action="store_true", help="create or update the rolling issue")

    p = sub.add_parser("autofix", help="let an agent attempt a fix and open a draft PR")
    p.add_argument("issue", nargs="?", help="issue URL or owner/repo#123")
    p.add_argument("--pick", action="store_true", help="use today's top pick")
    p.add_argument("--max-steps", type=int, default=12)
    p.add_argument("--no-push", action="store_true", help="edit and test, but don't open a PR")
    p.add_argument("--keep", action="store_true", help="keep the worktree")

    p = sub.add_parser("portfolio", help="build a page from your merged PRs")
    p.add_argument("--html", action="store_true")
    p.add_argument("--out")
    p.add_argument("--title", default="Open source work")
    return parser


def cmd_scan(args: argparse.Namespace, store: Store) -> int:
    query = build_query(label=args.label, bounty=args.bounty, text=args.text)
    print(f'{query or "*"} | open, unassigned')
    print()
    results = scan(
        store,
        label=args.label,
        bounty=args.bounty,
        text=args.text,
        language=args.language,
        min_stars=args.min_stars,
        limit=args.limit,
    )
    if not results:
        print("nothing matched. loosen the filters, or wait a minute if GitHub rate-limited you.")
        return 0

    shown = results[: args.top]
    print(f"{len(results)} issues matched, top {len(shown)} by merge likelihood:\n")
    for rank, item in enumerate(shown, 1):
        print(f"{rank:>2}. score {item.score:>3}  {item.repo} #{item.number}")
        print(f"    {item.title}")
        why = " · ".join(signal.detail for signal in item.top_signals(3))
        print(f"    {why}")
        print(f"    {item.url}")
        if args.watch:
            store.watch(item.url, item.repo, item.number, item.title, item.score)
    if args.watch:
        print(f"\nsaved {len(shown)} to your watch list")
    return 0


def cmd_claim(args: argparse.Namespace, store: Store) -> int:
    repo, number = parse_issue_ref(args.issue)
    issue, comments, timeline = fetch_claim_data(repo, number)
    verdict = assess_claim(issue, comments, timeline, me=current_user())

    print(f"{repo}#{number} - {issue.get('title', '')}")
    print(f"{verdict.status.upper()}: {verdict.headline()}")
    for reason in verdict.reasons:
        print(f"  - {reason}")

    rules = repo_guidelines(repo)
    if rules:
        print("repo rules:")
        for rule in rules:
            print(f"  - {rule}")

    if args.watch:
        store.watch(
            issue.get("html_url") or args.issue,
            repo,
            number,
            issue.get("title", ""),
        )
        print("saved to watch list")
    return 0 if verdict.safe else 2


def cmd_watch(args: argparse.Namespace, store: Store) -> int:
    if args.action == "remove":
        if not args.url:
            print("usage: contrib watch remove <url>", file=sys.stderr)
            return 1
        return 0 if store.unwatch(args.url) else 1

    if args.action == "check":
        rows = store.watched()
        if not rows:
            print("nothing watched yet. try: contrib scan --watch")
            return 0
        me = current_user()
        for row in rows:
            issue, comments, timeline = fetch_claim_data(row["repo"], row["number"])
            verdict = assess_claim(issue, comments, timeline, me=me)
            store.set_status(row["url"], verdict.status)
            mark = "!" if verdict.status in {"risky", "taken"} else "+"
            reasons = "; ".join(verdict.reasons)
            print(f"{mark} {row['repo']}#{row['number']}  {verdict.status:<6}  {reasons}")
        return 0

    rows = store.watched()
    if not rows:
        print("nothing watched yet. try: contrib scan --watch")
        return 0
    for row in rows:
        print(f"[{row['status']}] {row['repo']}#{row['number']}  {row['title']}")
        print(f"    {row['url']}")
    return 0


def cmd_track(args: argparse.Namespace) -> int:
    prs = open_prs(args.limit)
    if not prs:
        print("no open PRs. go find something with: contrib scan")
        return 0
    for pr in prs:
        repo = (pr.get("repository") or {}).get("nameWithOwner", "?")
        review = pr.get("reviewDecision") or "pending"
        draft = " [draft]" if pr.get("isDraft") else ""
        ci = ci_state(pr.get("statusCheckRollup"))
        days = age_days(pr.get("createdAt"))
        age = f"{days}d" if days is not None else "?"
        stale = "  stale" if days is not None and days >= 30 else ""
        print(f"#{pr['number']} {repo}{draft}  ci:{ci}  review:{review}  {age}{stale}")
        print(f"    {pr['title']}")
        print(f"    {pr['url']}")
    return 0


def cmd_nudge(args: argparse.Namespace) -> int:
    repo, number = parse_pr_ref(args.pr)
    pr = pr_detail(repo, number)
    days = age_days(pr.get("createdAt")) or 0
    ci = ci_state(pr.get("statusCheckRollup"))
    review = pr.get("reviewDecision") or "pending"
    print(f"{repo}#{number} - {pr.get('title', '')}  ({days} days old, ci:{ci}, review:{review})")
    print()
    print(draft_nudge(days, ci, review))
    print()
    print("tip: if it stays quiet, post the link on the project's mailing list")
    print("or forum, then move on.")
    return 0


def cmd_daily(args: argparse.Namespace, store: Store) -> int:
    body = build_daily(store, count=args.count, limit=args.limit, label=args.label)
    print(body)
    if args.post:
        print()
        print(publish_digest(body))
    return 0


def cmd_autofix(args: argparse.Namespace, store: Store) -> int:
    if not model_config()["token"]:
        print("autofix needs a model key. Set CONTRIB_MODEL_TOKEN to a key for any")
        print("OpenAI-compatible endpoint (CONTRIB_MODEL_URL / CONTRIB_MODEL override it).")
        print("In GitHub Actions, add it as the MODELS_TOKEN secret.")
        return 0
    ref = args.issue
    if args.pick or not ref:
        picked, _ = daily_picks(store, count=1)
        if not picked:
            print("nothing worth fixing today. try again later or loosen the filters.")
            return 0
        ref = picked[0][0].url
        print(f"picked: {ref}")
    result = autofix(ref, max_steps=args.max_steps, push=not args.no_push, keep=args.keep)
    for line in result.agent.transcript:
        print(line)
    print()
    print(f"changed: {', '.join(result.changed) or 'nothing'}")
    print(
        f"tests: {result.test_command or 'none detected'} -> "
        f"{'pass' if result.test_ok else 'fail'}"
    )
    if result.pr_url:
        print(f"draft PR: {result.pr_url}")
    elif result.changed:
        print(f"kept the worktree for review: {result.workspace}")
    return 0 if result.pr_url or not result.changed else 2


def cmd_portfolio(args: argparse.Namespace) -> int:
    prs = merged_prs()
    if not prs:
        print("no merged PRs found for this account yet.")
        return 0
    content = render_html(prs, args.title) if args.html else render_markdown(prs)
    if args.out:
        Path(args.out).write_text(content, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(content, end="")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    store = Store()
    try:
        if args.command == "scan":
            return cmd_scan(args, store)
        if args.command == "claim":
            return cmd_claim(args, store)
        if args.command == "watch":
            return cmd_watch(args, store)
        if args.command == "track":
            return cmd_track(args)
        if args.command == "nudge":
            return cmd_nudge(args)
        if args.command == "daily":
            return cmd_daily(args, store)
        if args.command == "autofix":
            return cmd_autofix(args, store)
        if args.command == "portfolio":
            return cmd_portfolio(args)
        return 1
    except GhError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except AgentError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        store.close()
