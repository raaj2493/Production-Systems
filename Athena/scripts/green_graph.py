#!/usr/bin/env python3
"""
GitHub Contribution Graph ("Green Graph") Commit Generator.

Creates backdated (or scheduled) empty git commits across a date range with
configurable commits-per-day range and options to skip days in between.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import random
import subprocess
import sys
from pathlib import Path

WEEKDAY_MAP = {
    "mon": 0, "monday": 0, "0": 0,
    "tue": 1, "tuesday": 1, "1": 1,
    "wed": 2, "wednesday": 2, "2": 2,
    "thu": 3, "thursday": 3, "3": 3,
    "fri": 4, "friday": 4, "4": 4,
    "sat": 5, "saturday": 5, "5": 5,
    "sun": 6, "sunday": 6, "6": 6,
}


def parse_date(value: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value.strip())
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Invalid date '{value}'. Expected YYYY-MM-DD."
        ) from exc


def parse_weekdays(value: str) -> set[int]:
    if not value.strip():
        return set()
    result: set[int] = set()
    for part in value.split(","):
        key = part.strip().lower()
        if not key:
            continue
        if key not in WEEKDAY_MAP:
            raise ValueError(
                f"Invalid weekday '{part}'. Use mon,tue,wed,thu,fri,sat,sun or 0-6."
            )
        result.add(WEEKDAY_MAP[key])
    return result


def parse_skip_dates(value: str) -> set[dt.date]:
    if not value.strip():
        return set()
    return {parse_date(part) for part in value.split(",") if part.strip()}


def run_git(args: list[str], env: dict[str, str] | None = None, cwd: Path | None = None) -> str:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd) if cwd else None,
        env=merged_env,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout.strip()


def prompt_if_missing(args: argparse.Namespace) -> argparse.Namespace:
    if args.start_date is None:
        raw = input("Start date (YYYY-MM-DD): ").strip()
        args.start_date = parse_date(raw)

    if args.end_date is None:
        raw = input("End date (YYYY-MM-DD): ").strip()
        args.end_date = parse_date(raw)

    if args.min_commits is None:
        raw = input("Min commits per active day [1]: ").strip()
        args.min_commits = int(raw) if raw else 1

    if args.max_commits is None:
        raw = input("Max commits per active day [5]: ").strip()
        args.max_commits = int(raw) if raw else 5

    if args.skip_prob is None:
        raw = input("Probability (0.0 - 1.0) to randomly skip a day [0.2]: ").strip()
        args.skip_prob = float(raw) if raw else 0.2

    if args.skip_weekdays is None:
        raw = input("Weekdays to always skip (e.g. sat,sun or blank for none): ").strip()
        args.skip_weekdays = raw

    if args.skip_dates is None:
        raw = input("Specific dates to skip (comma-separated YYYY-MM-DD or blank): ").strip()
        args.skip_dates = raw

    return args


def build_schedule(
    start_date: dt.date,
    end_date: dt.date,
    min_commits: int,
    max_commits: int,
    skip_prob: float,
    skip_weekdays: set[int],
    skip_dates: set[dt.date],
    rng: random.Random,
) -> list[tuple[dt.date, int]]:
    schedule: list[tuple[dt.date, int]] = []
    current = start_date
    while current <= end_date:
        if current in skip_dates or current.weekday() in skip_weekdays:
            schedule.append((current, 0))
        elif skip_prob > 0 and rng.random() < skip_prob:
            schedule.append((current, 0))
        else:
            count = rng.randint(min_commits, max_commits)
            schedule.append((current, count))
        current += dt.timedelta(days=1)
    return schedule


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate backdated commits to fill a GitHub contribution graph."
    )
    parser.add_argument("--start-date", type=parse_date, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", type=parse_date, help="End date (YYYY-MM-DD)")
    parser.add_argument("--min-commits", type=int, help="Minimum commits per active day")
    parser.add_argument("--max-commits", type=int, help="Maximum commits per active day")
    parser.add_argument(
        "--skip-prob",
        type=float,
        help="Probability (0.0 to 1.0) of skipping a day in the range",
    )
    parser.add_argument(
        "--skip-weekdays",
        type=str,
        help="Comma-separated weekdays to skip (e.g. sat,sun or 5,6)",
    )
    parser.add_argument(
        "--skip-dates",
        type=str,
        help="Comma-separated specific dates (YYYY-MM-DD) to skip",
    )
    parser.add_argument("--seed", type=int, default=None, help="Random seed")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the commit schedule without creating any commits",
    )
    parser.add_argument(
        "--push",
        action="store_true",
        help="Push commits to origin after creating them",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Skip interactive confirmation prompt",
    )

    args = parser.parse_args()

    # If any core parameter is omitted, prompt interactively; otherwise apply defaults.
    interactive = args.start_date is None or args.end_date is None
    if interactive:
        args = prompt_if_missing(args)
    else:
        if args.min_commits is None:
            args.min_commits = 1
        if args.max_commits is None:
            args.max_commits = 5
        if args.skip_prob is None:
            args.skip_prob = 0.0
        if args.skip_weekdays is None:
            args.skip_weekdays = ""
        if args.skip_dates is None:
            args.skip_dates = ""

    if args.end_date < args.start_date:
        print("Error: --end-date must be on or after --start-date.", file=sys.stderr)
        return 1
    if args.min_commits < 0 or args.max_commits < args.min_commits:
        print("Error: invalid commit range (require 0 <= min <= max).", file=sys.stderr)
        return 1
    if not (0.0 <= args.skip_prob <= 1.0):
        print("Error: --skip-prob must be between 0.0 and 1.0.", file=sys.stderr)
        return 1

    try:
        skip_weekdays = parse_weekdays(args.skip_weekdays)
        skip_dates = parse_skip_dates(args.skip_dates)
    except (ValueError, argparse.ArgumentTypeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    repo_root = Path(run_git(["rev-parse", "--show-toplevel"]))
    staged_check = subprocess.run(
        ["git", "diff", "--cached", "--quiet"],
        cwd=str(repo_root),
        check=False,
    )
    if staged_check.returncode != 0 and not args.dry_run:
        print(
            "Error: You have staged changes in the git index. "
            "Please commit or unstage them before running this script.",
            file=sys.stderr,
        )
        return 1

    rng = random.Random(args.seed)
    schedule = build_schedule(
        start_date=args.start_date,
        end_date=args.end_date,
        min_commits=args.min_commits,
        max_commits=args.max_commits,
        skip_prob=args.skip_prob,
        skip_weekdays=skip_weekdays,
        skip_dates=skip_dates,
        rng=rng,
    )

    total_days = len(schedule)
    active_days = sum(1 for _, c in schedule if c > 0)
    skipped_days = total_days - active_days
    total_commits = sum(c for _, c in schedule)

    print(f"Repository:    {repo_root}")
    print(f"Date range:    {args.start_date} -> {args.end_date} ({total_days} days)")
    print(f"Active days:   {active_days} | Skipped days: {skipped_days}")
    print(f"Total commits: {total_commits}")
    print("-" * 50)
    for day, count in schedule:
        marker = "SKIP" if count == 0 else "#" * min(count, 20)
        print(f"  {day.isoformat()} ({day.strftime('%a')}): {count:2d}  {marker}")

    if args.dry_run:
        print("\nDry run complete. No commits created.")
        return 0

    if not args.yes:
        confirm = input(f"\nCreate {total_commits} empty commits? [y/N]: ").strip().lower()
        if confirm not in {"y", "yes"}:
            print("Aborted.")
            return 0

    local_tz = dt.datetime.now().astimezone().tzinfo
    created = 0
    for day, count in schedule:
        if count == 0:
            continue
        # Generate sorted timestamps within the day for clean chronological history
        seconds_offsets = sorted(rng.sample(range(9 * 3600, 23 * 3600), k=min(count, 14 * 3600)))
        for idx, sec in enumerate(seconds_offsets, start=1):
            commit_dt = dt.datetime.combine(day, dt.time(0, 0), tzinfo=local_tz) + dt.timedelta(
                seconds=sec
            )
            iso_ts = commit_dt.isoformat()
            env = {
                "GIT_AUTHOR_DATE": iso_ts,
                "GIT_COMMITTER_DATE": iso_ts,
            }
            msg = f"chore(activity): log {day.isoformat()} ({idx}/{count})"
            run_git(["commit", "--allow-empty", "-m", msg], env=env, cwd=repo_root)
            created += 1

    print(f"\nCreated {created} commits.")

    if args.push:
        branch = run_git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=repo_root)
        print(f"Pushing to origin/{branch}...")
        run_git(["push", "origin", branch], cwd=repo_root)
        print("Push complete.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
