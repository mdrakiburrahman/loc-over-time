#!/usr/bin/env python3
"""
Git LOC Over Time — Visualize lines of code contributed per author per month.

Generates a stacked area chart (GitHub-style) showing the top N contributors
by lines added, broken down by month.
"""

import argparse
import subprocess
import sys
from collections import defaultdict
from datetime import datetime

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.ticker as ticker
import pandas as pd


COMMIT_SEP = "|||"
COMMIT_PREFIX = f"COMMIT{COMMIT_SEP}"


def get_git_log(repo_path: str) -> str:
    """Run git log --numstat and return raw stdout."""
    cmd = [
        "git", "-C", repo_path, "log",
        f"--format={COMMIT_PREFIX}%ae{COMMIT_SEP}%aI",
        "--numstat", "--no-merges",
    ]
    result = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if result.returncode != 0:
        print(f"Error running git log: {result.stderr}", file=sys.stderr)
        sys.exit(1)
    return result.stdout


def parse_git_log(output: str) -> dict[str, dict[str, int]]:
    """Parse git-log output into {email: {YYYY-MM: lines_added}}."""
    monthly_loc: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    current_email = None
    current_month = None

    for line in output.splitlines():
        line = line.strip()
        if not line:
            continue

        if line.startswith(COMMIT_PREFIX):
            parts = line.split(COMMIT_SEP)
            if len(parts) >= 3:
                current_email = parts[1]
                try:
                    dt = datetime.fromisoformat(parts[2])
                    current_month = dt.strftime("%Y-%m")
                except ValueError:
                    current_month = None
            continue

        # numstat line: additions <TAB> deletions <TAB> path
        if current_email and current_month:
            cols = line.split("\t")
            if len(cols) >= 3:
                try:
                    additions = int(cols[0])
                    monthly_loc[current_email][current_month] += additions
                except ValueError:
                    pass  # binary files show '-'

    return monthly_loc


def plot_contributions(monthly_loc: dict, top_n: int = 15) -> None:
    """Render a GitHub-style stacked area chart and save to PNG."""
    # Rank authors by total lines added
    totals = {e: sum(m.values()) for e, m in monthly_loc.items()}
    top_authors = sorted(totals, key=totals.get, reverse=True)[:top_n]

    # Build a sorted list of every month in the dataset
    all_months = sorted({m for months in monthly_loc.values() for m in months})
    month_dates = [datetime.strptime(m, "%Y-%m") for m in all_months]

    # Build a DataFrame: columns = authors, index = month datetimes
    data = {
        email: [monthly_loc[email].get(m, 0) for m in all_months]
        for email in top_authors
    }
    df = pd.DataFrame(data, index=month_dates)

    # ---- Plot ----
    fig, ax = plt.subplots(figsize=(24, 12))

    colors = plt.cm.tab20.colors[:top_n]

    # Line chart — one line per contributor
    for i, email in enumerate(top_authors):
        ax.plot(
            df.index,
            df[email],
            label=f"{email}  ({totals[email]:,})",
            color=colors[i],
            linewidth=1.5,
            alpha=0.9,
        )

    # Right-edge labels — de-overlap with iterative nudging
    last_date = df.index[-1]
    raw_ys = {email: df[email].iloc[-1] for email in top_authors}

    # Sort by raw y so we can push upward from the bottom
    by_y = sorted(top_authors, key=lambda e: raw_ys[e])
    ax.figure.canvas.draw()  # force y-limits to settle
    y_lo, y_hi = ax.get_ylim()
    min_gap = (y_hi - y_lo) * 0.035  # ~3.5 % of axis height per label

    adjusted: dict[str, float] = {}
    for email in by_y:
        y = raw_ys[email]
        # push above previous label if too close
        for prev_y in sorted(adjusted.values()):
            if abs(y - prev_y) < min_gap:
                y = prev_y + min_gap
        adjusted[email] = y

    for i, email in enumerate(top_authors):
        short = email.split("@")[0]
        last_val = int(raw_ys[email])
        needs_arrow = abs(adjusted[email] - raw_ys[email]) > min_gap * 0.3
        ax.annotate(
            f"{short}  {last_val:,}",
            xy=(last_date, raw_ys[email]),
            xytext=(last_date, adjusted[email]),
            textcoords="data",
            fontsize=13,
            color=colors[i],
            fontweight="bold",
            va="center",
            ha="left",
            clip_on=False,
            annotation_clip=False,
            arrowprops=dict(
                arrowstyle="-",
                color=colors[i],
                lw=0.6,
                alpha=0.5,
            ) if needs_arrow else None,
        )

    # Extra right margin for labels
    fig.subplots_adjust(right=0.78)

    # Ranked legend (vertical, top contributor first)
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(
        handles,
        labels,
        loc="upper left",
        fontsize=12,
        ncol=1,
        framealpha=0.9,
        title="Contributor  (total LOC)",
        title_fontsize=13,
    )

    # X-axis: adaptive tick interval
    span_months = (month_dates[-1] - month_dates[0]).days / 30
    if span_months > 48:
        ax.xaxis.set_major_locator(mdates.MonthLocator(interval=6))
    elif span_months > 24:
        ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    else:
        ax.xaxis.set_major_locator(mdates.MonthLocator(interval=1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))

    # Y-axis: comma-separated thousands
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{int(x):,}"))

    ax.set_xlabel("Month", fontsize=12)
    ax.set_ylabel("Lines Added", fontsize=12)
    ax.set_title(
        "Git Contributions Over Time — Lines Added per Month (Top 15)",
        fontsize=14,
        fontweight="bold",
    )
    ax.grid(True, axis="y", alpha=0.3)
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()

    out_path = "loc_over_time.png"
    fig.savefig(out_path, dpi=150)
    print(f"Chart saved to {out_path}")
    plt.show()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Visualize git LOC contributions over time (GitHub-style)."
    )
    parser.add_argument("repo", help="Path to the git repository to analyse")
    parser.add_argument(
        "--top",
        type=int,
        default=15,
        help="Number of top contributors to plot (default: 15)",
    )
    args = parser.parse_args()

    print(f"Analysing repository: {args.repo}")
    raw = get_git_log(args.repo)

    print("Parsing git log …")
    monthly_loc = parse_git_log(raw)
    print(f"Found {len(monthly_loc)} unique contributors")

    plot_contributions(monthly_loc, top_n=args.top)


if __name__ == "__main__":
    main()
