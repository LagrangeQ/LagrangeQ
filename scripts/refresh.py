#!/usr/bin/env python3
"""Generate the public profile from merged PRs in explicitly selected upstreams."""
import html
import json
import re
import subprocess
from pathlib import Path

ACCOUNT = "LagrangeQ"
UPSTREAMS = ("Wei-Shaw/sub2api", "QuantumNous/new-api")
# Only add a release after checking that it contains the upstream merge commit.
VERIFIED_RELEASES = {
    ("Wei-Shaw/sub2api", 9060): "v0.2.26",
    ("Wei-Shaw/sub2api", 9411): "v0.2.30",
    ("Wei-Shaw/sub2api", 9409): "v0.2.33",
    ("Wei-Shaw/sub2api", 9413): "v0.2.33",
}

def api(*args):
    return json.loads(subprocess.check_output(["gh", "api", *args], text=True))

def merged_prs(repo):
    query = f"repo:{repo} is:pr is:merged is:public author:{ACCOUNT}"
    prs = {}
    for page in range(1, 11):
        result = api("--method", "GET", "search/issues", "-f", f"q={query}",
                     "-F", "per_page=100", "-F", f"page={page}")
        if result.get("incomplete_results"):
            raise RuntimeError(f"Incomplete search for {repo}")
        total = result["total_count"]
        if total > 1000:
            raise RuntimeError(f"Search result exceeds API limit for {repo}")
        for item in result["items"]:
            number = item["number"]
            if (item["repository_url"].lower() != f"https://api.github.com/repos/{repo}".lower()
                or item["user"]["login"].lower() != ACCOUNT.lower()
                or not item.get("pull_request", {}).get("merged_at")):
                raise RuntimeError(f"Unexpected search result for {repo}")
            prs[number] = item
        if len(prs) == total:
            return sorted(prs.values(), key=lambda p: p["pull_request"]["merged_at"], reverse=True)
        if not result["items"]:
            break
    raise RuntimeError(f"Pagination incomplete for {repo}")

def safe_title(value):
    return html.escape(" ".join(value.split()), quote=False).replace("|", "&#124;").replace("[", "&#91;").replace("]", "&#93;").replace("`", "&#96;").replace("*", "&#42;").replace("_", "&#95;").replace("~", "&#126;").replace("\\", "&#92;")

def render(records):
    total = sum(len(prs) for _, prs in records)
    active = sum(bool(prs) for _, prs in records)
    lines = ["## Open source contributions", "",
             f"**{total} merged pull request{'s' if total != 1 else ''}** · "
             f"**{active} upstream project{'s' if active != 1 else ''}**", ""]
    for repo, prs in records:
        if not prs:
            continue
        lines += [f"### [{repo}](https://github.com/{repo})", "",
                  f"[Merged PRs](https://github.com/{repo}/pulls?q=is%3Apr+is%3Amerged+author%3A{ACCOUNT}) · [Contributors](https://github.com/{repo}/graphs/contributors)", "",
                  "| Pull request | Merged | Verified release |", "| --- | --- | --- |"]
        for item in prs:
            n = item["number"]
            date = item["pull_request"]["merged_at"][:10]
            release = VERIFIED_RELEASES.get((repo, n))
            version = f"[{release}](https://github.com/{repo}/releases/tag/{release})" if release else "—"
            lines.append(f"| [#{n}](https://github.com/{repo}/pull/{n}) {safe_title(item['title'])} | {date} | {version} |")
        lines.append("")
    lines += ["<sub>Generated from GitHub's public merged pull request records for selected upstream projects. Release links are independently verified; — means release inclusion has not been verified. Dates are UTC.</sub>", ""]
    return "\n".join(lines)

if __name__ == "__main__":
    results = [(repo, merged_prs(repo)) for repo in UPSTREAMS]
    # A failed query raises before the existing README is replaced.
    Path(__file__).resolve().parents[1].joinpath("README.md").write_text(render(results), encoding="utf-8")
