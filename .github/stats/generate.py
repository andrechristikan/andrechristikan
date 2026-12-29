"""Build assets/stats/*.svg from public GitHub data. Needs GITHUB_TOKEN in the environment."""
import json
import os
import re
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path

from card import CREAM, GREEN, INK, MUTED, PAPER, card, text

LOGIN = "andrechristikan"
FIRST_YEAR = 2017
OUT = Path(__file__).resolve().parents[2] / "assets" / "stats"


def request(url, payload=None):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode() if payload else None,
        headers={
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res), res.headers.get("Link") or ""


def fetch():
    years = " ".join(
        f'y{y}: contributionsCollection(from: "{y}-01-01T00:00:00Z", to: "{y}-12-31T23:59:59Z")'
        " { totalCommitContributions totalPullRequestReviewContributions"
        " contributionCalendar { totalContributions } }"
        for y in range(FIRST_YEAR, date.today().year + 1)
    )
    query = f"""{{
      user(login: "{LOGIN}") {{
        followers {{ totalCount }}
        repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {{
          nodes {{
            name stargazerCount forkCount
            languages(first: 20) {{ edges {{ size node {{ name }} }} }}
          }}
        }}
        last: contributionsCollection {{
          contributionCalendar {{
            totalContributions
            weeks {{ firstDay contributionDays {{ contributionCount }} }}
          }}
        }}
        {years}
      }}
      prs: search(query: "author:{LOGIN} type:pr is:public", type: ISSUE) {{ issueCount }}
      issues: search(query: "author:{LOGIN} type:issue is:public", type: ISSUE) {{ issueCount }}
    }}"""
    body, _ = request("https://api.github.com/graphql", {"query": query})
    if body.get("errors"):
        raise SystemExit(f"GitHub GraphQL failed: {body['errors']}")
    return body["data"]


def count_pushes(repos):
    """GitHub keeps this log from March 2023 onwards."""
    total = 0
    for repo in repos:
        url = (
            f"https://api.github.com/repos/{LOGIN}/{repo['name']}/activity"
            f"?activity_type=push&actor={LOGIN}&per_page=100"
        )
        while url:
            page, link = request(url)
            total += len(page)
            following = re.search(r'<([^>]+)>; rel="next"', link)
            url = following and following[1]
    return total


def grade(commits, prs, issues, reviews, stars, followers):
    """Same medians, weights and thresholds as github-readme-stats."""
    fast = lambda x: 1 - 2**-x
    slow = lambda x: x / (1 + x)
    score = (
        2 * fast(commits / 1000)
        + 3 * fast(prs / 50)
        + fast(issues / 25)
        + fast(reviews / 2)
        + 4 * slow(stars / 50)
        + slow(followers / 10)
    ) / 12
    percentile = (1 - score) * 100
    levels = zip((1, 12.5, 25, 37.5, 50, 62.5, 75, 87.5, 100), "S A+ A A- B+ B B- C+ C".split())
    return next(level for limit, level in levels if percentile <= limit)


def stats_card(level, figures):
    body = [
        text(34, 54, 22, "Grade", MUTED),
        text(26, 196, 164, level, GREEN, tracking=-0.05),
    ]
    for i, (label, value) in enumerate(figures):
        x, y = 318 + i % 3 * 172, 78 + i // 3 * 100
        body += [
            text(x, y, 44, f"{value:,}", PAPER, tracking=-0.03),
            text(x, y + 32, 20, label, MUTED),
        ]
    summary = ", ".join(f"{value:,} {label.lower()}" for label, value in figures)
    return card(846, 246, f"GitHub stats: grade {level}, {summary}", body)


def languages_card(sizes):
    total = sum(sizes.values())
    top = [(name, size / total * 100) for name, size in sizes.most_common(5)]
    colours = [INK, "#2f7d2b", "#8a6d1f", "#6d7075", "#a3a19a"]
    body = [
        text(30, 46, 20, "Most used language", INK),
        text(29, 98, 44, top[0][0], INK, tracking=-0.03),
        text(393, 98, 30, f"{top[0][1]:.1f}%", INK, tracking=-0.02, anchor="end"),
    ]
    x, room = 30.0, 363 - 3 * (len(top) - 1)
    widths = [max(share / 100 * room, 5) for _, share in top]
    widths[0] -= sum(widths) - room
    for width, colour in zip(widths, colours):
        body.append(f'<rect x="{x:.1f}" y="120" width="{width:.1f}" height="16" fill="{colour}"/>')
        x += width + 3
    for i, ((name, share), colour) in enumerate(zip(top[1:], colours[1:])):
        x, y = 30 + i % 2 * 190, 176 + i // 2 * 34
        body += [
            f'<rect x="{x}" y="{y - 12}" width="12" height="12" fill="{colour}"/>',
            text(x + 20, y, 18, f"{name} {share:.1f}%", INK),
        ]
    summary = ", ".join(f"{name} {share:.1f}%" for name, share in top)
    return card(423, 240, f"Most used languages: {summary}", body, CREAM)


def stars_card(repos):
    total = sum(r["stargazerCount"] for r in repos)
    top = max(repos, key=lambda r: r["stargazerCount"])
    body = [
        text(30, 46, 20, "Total stars, all repositories", INK),
        text(26, 154, 118, f"{total:,}", INK, tracking=-0.05),
        '<path fill="#2f7d2b" transform="translate(306 72) scale(3.6)" d="M12 0l3.7 7.9 8.6 1.1-6.3 6 1.6 8.5L12 19.4l-7.6 4.1L6 15-.3 9l8.6-1.1z"/>',
        text(30, 206, 18, top["name"], INK),
        text(393, 206, 18, f"{top['stargazerCount']:,}", INK, anchor="end"),
    ]
    return card(423, 240, f"{total:,} GitHub stars across all repositories", body, CREAM)


def activity_card(calendar):
    weeks = [
        (date.fromisoformat(w["firstDay"]), sum(d["contributionCount"] for d in w["contributionDays"]))
        for w in calendar["weeks"]
    ]
    total, peak = calendar["totalContributions"], max(count for _, count in weeks) or 1
    pitch, base = 782 / len(weeks), 194
    body = [
        text(31, 58, 34, f"{total:,} contributions", PAPER, tracking=-0.03),
        text(814, 58, 20, "Last 12 months, by week", MUTED, anchor="end"),
    ]
    month = weeks[0][0].month
    label_end = 0
    for i, (start, count) in enumerate(weeks):
        x, height = 32 + i * pitch, max(count / peak * 104, 3)
        body.append(
            f'<rect class="bar" style="animation-delay:{i * 12}ms" x="{x:.1f}" y="{base - height:.1f}"'
            f' width="{pitch - 4:.1f}" height="{height:.1f}" fill="{GREEN if count else "#4a4f57"}"/>'
        )
        if start.month != month:
            month = start.month
            if x >= label_end and x < 780:
                body.append(text(x, base + 28, 18, f"{start:%b}", MUTED))
                label_end = x + 100
    style = (
        ".bar{transform-box:fill-box;transform-origin:bottom;animation:grow .6s cubic-bezier(.2,.7,.2,1) both}"
        "@keyframes grow{from{transform:scaleY(0)}}"
        "@media (prefers-reduced-motion:reduce){.bar{animation:none}}"
    )
    return card(846, 246, f"{total:,} contributions in the last 12 months", body, style=style)


def main():
    data = fetch()
    user = data["user"]
    repos = user["repositories"]["nodes"]
    years = [value for key, value in user.items() if re.fullmatch(r"y\d{4}", key)]
    commits = sum(y["totalCommitContributions"] for y in years)
    prs, issues = data["prs"]["issueCount"], data["issues"]["issueCount"]
    level = grade(
        commits,
        prs,
        issues,
        sum(y["totalPullRequestReviewContributions"] for y in years),
        sum(r["stargazerCount"] for r in repos),
        user["followers"]["totalCount"],
    )
    sizes = Counter()
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            sizes[edge["node"]["name"]] += edge["size"]

    OUT.mkdir(parents=True, exist_ok=True)
    cards = {
        "overview": stats_card(level, [
            ("Commits", commits),
            ("Pushes", count_pushes(repos)),
            ("Pull requests", prs),
            ("Issues", issues),
            ("Forks", sum(r["forkCount"] for r in repos)),
            ("Contributions", sum(y["contributionCalendar"]["totalContributions"] for y in years)),
        ]),
        "languages": languages_card(sizes),
        "stars": stars_card(repos),
        "activity": activity_card(user["last"]["contributionCalendar"]),
    }
    for name, svg in cards.items():
        (OUT / f"{name}.svg").write_text(svg)


if __name__ == "__main__":
    main()
