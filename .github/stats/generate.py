"""Build assets/stats/*.svg from public GitHub data. Needs GITHUB_TOKEN in the environment."""
import json
import os
import re
import urllib.request
from datetime import date
from pathlib import Path

from card import GREEN, THEMES, image, text

LOGIN = "andrechristikan"
FIRST_YEAR = 2017
OUT = Path(__file__).resolve().parents[2] / "assets" / "stats"

# The two images sit side by side on a desktop and stack on a phone, so both share one size.
WIDTH, HEIGHT, GAP = 423, 180, 18
ROW = 94

# Phosphor icons (MIT), on a 256 by 256 grid, by the label they stand in front of.
ICONS = {
    "Stars": "M239.18,97.26A16.38,16.38,0,0,0,224.92,86l-59-4.76L143.14,26.15a16.36,16.36,0,0,0-30.27,0L90.11,81.23,31.08,86a16.46,16.46,0,0,0-9.37,28.86l45,38.83L53,211.75a16.38,16.38,0,0,0,24.5,17.82L128,198.49l50.53,31.08A16.4,16.4,0,0,0,203,211.75l-13.76-58.07,45-38.83A16.43,16.43,0,0,0,239.18,97.26Zm-15.34,5.47-48.7,42a8,8,0,0,0-2.56,7.91l14.88,62.8a.37.37,0,0,1-.17.48c-.18.14-.23.11-.38,0l-54.72-33.65a8,8,0,0,0-8.38,0L69.09,215.94c-.15.09-.19.12-.38,0a.37.37,0,0,1-.17-.48l14.88-62.8a8,8,0,0,0-2.56-7.91l-48.7-42c-.12-.1-.23-.19-.13-.5s.18-.27.33-.29l63.92-5.16A8,8,0,0,0,103,91.86l24.62-59.61c.08-.17.11-.25.35-.25s.27.08.35.25L153,91.86a8,8,0,0,0,6.75,4.92l63.92,5.16c.15,0,.24,0,.33.29S224,102.63,223.84,102.73Z",
    "Forks": "M224,64a32,32,0,1,0-40,31v17a8,8,0,0,1-8,8H80a8,8,0,0,1-8-8V95a32,32,0,1,0-16,0v17a24,24,0,0,0,24,24h40v25a32,32,0,1,0,16,0V136h40a24,24,0,0,0,24-24V95A32.06,32.06,0,0,0,224,64ZM48,64A16,16,0,1,1,64,80,16,16,0,0,1,48,64Zm96,128a16,16,0,1,1-16-16A16,16,0,0,1,144,192ZM192,80a16,16,0,1,1,16-16A16,16,0,0,1,192,80Z",
    "Pull requests": "M104,64A32,32,0,1,0,64,95v66a32,32,0,1,0,16,0V95A32.06,32.06,0,0,0,104,64ZM56,64A16,16,0,1,1,72,80,16,16,0,0,1,56,64ZM88,192a16,16,0,1,1-16-16A16,16,0,0,1,88,192Zm120-31V110.63a23.85,23.85,0,0,0-7-17L163.31,56H192a8,8,0,0,0,0-16H144a8,8,0,0,0-8,8V96a8,8,0,0,0,16,0V67.31L189.66,105a8,8,0,0,1,2.34,5.66V161a32,32,0,1,0,16,0Zm-8,47a16,16,0,1,1,16-16A16,16,0,0,1,200,208Z",
    "Total contributions": "M248,120H183.42a56,56,0,0,0-110.84,0H8a8,8,0,0,0,0,16H72.58a56,56,0,0,0,110.84,0H248a8,8,0,0,0,0-16ZM128,168a40,40,0,1,1,40-40A40,40,0,0,1,128,168Z",
    "Contributions in the last 12 months": "M224,200h-8V40a8,8,0,0,0-8-8H152a8,8,0,0,0-8,8V80H96a8,8,0,0,0-8,8v40H48a8,8,0,0,0-8,8v64H32a8,8,0,0,0,0,16H224a8,8,0,0,0,0-16ZM160,48h40V200H160ZM104,96h40V200H104ZM56,144H88v56H56Z",
}


def request(url, payload):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def fetch():
    years = " ".join(
        f'y{y}: contributionsCollection(from: "{y}-01-01T00:00:00Z", to: "{y}-12-31T23:59:59Z")'
        " { contributionCalendar { totalContributions } }"
        for y in range(FIRST_YEAR, date.today().year + 1)
    )
    query = f"""{{
      user(login: "{LOGIN}") {{
        repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {{
          nodes {{ stargazerCount forkCount }}
        }}
        last: contributionsCollection {{
          contributionCalendar {{
            totalContributions
            weeks {{ contributionDays {{ contributionCount }} }}
          }}
        }}
        {years}
      }}
      prs: search(query: "author:{LOGIN} type:pr is:public", type: ISSUE) {{ issueCount }}
    }}"""
    body = request("https://api.github.com/graphql", {"query": query})
    if body.get("errors"):
        raise SystemExit(f"GitHub GraphQL failed: {body['errors']}")
    return body["data"]


def stat(x, y, width, label, value, theme):
    return [
        f'<rect x="{x}" y="{y}" width="{width}" height="1" fill="{theme["line"]}"/>',
        f'<path fill="{theme["muted"]}" transform="translate({x} {y + 15}) scale({18 / 256})" d="{ICONS[label]}"/>',
        text(x + 25, y + 30, 16, label, theme["muted"]),
        text(x, y + 65, 32, f"{value:,}", theme["ink"], tracking=-0.03),
    ]


def overview_image(figures, theme):
    body = []
    for i, (label, value) in enumerate(figures):
        body += stat(i % 2 * WIDTH / 2, i // 2 * ROW, WIDTH / 2 - GAP, label, value, theme)
    summary = ", ".join(f"{value:,} {label.lower()}" for label, value in figures)
    return image(WIDTH, HEIGHT, f"GitHub stats: {summary}", body)


def activity_image(total, weeks, theme):
    peak = max(weeks) or 1
    pitch, base = (WIDTH - GAP + 2.5) / len(weeks), ROW + 65
    body = stat(0, 0, WIDTH - GAP, "Contributions in the last 12 months", total, theme)
    for i, count in enumerate(weeks):
        height = max(count / peak * 76, 2)
        body.append(
            f'<rect class="bar" style="animation-delay:{i * 12}ms" x="{i * pitch:.1f}" y="{base - height:.1f}"'
            f' width="{pitch - 2.5:.1f}" height="{height:.1f}" rx="1" fill="{GREEN if count else theme["line"]}"/>'
        )
    style = (
        ".bar{transform-box:fill-box;transform-origin:bottom;animation:grow .6s cubic-bezier(.2,.7,.2,1) both}"
        "@keyframes grow{from{transform:scaleY(0)}}"
        "@media (prefers-reduced-motion:reduce){.bar{animation:none}}"
    )
    return image(WIDTH, HEIGHT, f"{total:,} contributions in the last 12 months", body, style)


def write(figures, total, weeks):
    OUT.mkdir(parents=True, exist_ok=True)
    for name, theme in THEMES.items():
        (OUT / f"overview-{name}.svg").write_text(overview_image(figures, theme))
        (OUT / f"activity-{name}.svg").write_text(activity_image(total, weeks, theme))


def main():
    data = fetch()
    user = data["user"]
    repos = user["repositories"]["nodes"]
    years = [value for key, value in user.items() if re.fullmatch(r"y\d{4}", key)]
    calendar = user["last"]["contributionCalendar"]
    write(
        [
            ("Stars", sum(r["stargazerCount"] for r in repos)),
            ("Forks", sum(r["forkCount"] for r in repos)),
            ("Pull requests", data["prs"]["issueCount"]),
            ("Total contributions", sum(y["contributionCalendar"]["totalContributions"] for y in years)),
        ],
        calendar["totalContributions"],
        [sum(day["contributionCount"] for day in week["contributionDays"]) for week in calendar["weeks"]],
    )


if __name__ == "__main__":
    main()
