"""Refresh portfolio/index.html from its contribution and review rows. Use --check to detect stale totals."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

PAGE = Path(__file__).resolve().parents[1] / "portfolio/index.html"


def render(html):
    # Share the exact outcome labels used by the browser's filter.
    labels = dict(json.loads(re.search(r'const directLabels = new Map\((\[.*?\])\);', html, re.S)[1]))
    totals = Counter()
    seen = set()
    project_names = {}
    rows = re.findall(r'<tr\b[^>]*data-project=.*?</tr>', html, re.S)
    if not rows or len(rows) != html.count('class="pr"'):
        raise ValueError("Check review row markup before updating totals")
    for row in rows:
        url = re.search(r'class="pr" href="([^"]+)"', row)[1].lower().rstrip("/")
        if url in seen:
            raise ValueError(f"Duplicate PR: {url}")
        seen.add(url)
        repository = re.fullmatch(r'https://github\.com/([^/]+/[^/]+)/pull/\d+', url)[1]
        name = re.search(r'class="pr" href="[^"]+">([^<]+)', row)[1].strip()
        if re.search(r'data-project="([^"]+)"', row)[1] != repository:
            raise ValueError(f"Project filter key must match {repository}: {url}")
        if repository.startswith("apache/") and not name.startswith("Apache "):
            raise ValueError(f"Missing Apache prefix: {url}")
        expected = project_names.setdefault(repository, name)
        if expected != name:
            raise ValueError(f"Conflicting names for {repository}: {expected!r} and {name!r}")
        status = re.search(r'data-status="([^"]+)"', row)[1]
        if status not in {"direct", "quiet", "inferred", "independent", "pending", "closed"}:
            raise ValueError(f"Unknown outcome for {url}: {status}")
        totals[status] += 1
        if status == "direct":
            label = re.search(r'class="status direct">([^<]+)<', row)[1].strip()
            totals[labels[label]] += 1

    patches = re.findall(r'<tr data-repo="([^"]+)">\s*<td><a class="patch" href="([^"]+)"', html)
    if not patches or len(patches) != html.count('class="patch"'):
        raise ValueError("Check contribution row markup")
    for repo, url in patches:
        url = url.lower()
        if not re.fullmatch(r'https://github\.com/' + re.escape(repo) + r'/pull/\d+', url):
            raise ValueError(f"Contribution repository mismatch: {url}")
        if url in seen or repo.startswith('shihchengwei-lab/'):
            raise ValueError(f"Duplicate or personal PR: {url}")
        seen.add(url)
    totals["merged"] = len(patches)
    totals["projects"] = len({repo for repo, _ in patches})
    totals["all"] = len(rows)
    totals["public"] = len(rows) - totals["quiet"]
    if totals["direct"] != totals["acted"] + totals["confirmed"]:
        raise ValueError("Direct responses must split into action and confirmation")

    def replace(pattern, value):
        nonlocal html
        html, n = re.subn(pattern, lambda m: m[1] + str(value) + m[2], html)
        if n != 1:
            raise ValueError(f"Expected one match for {pattern}, got {n}")

    def count(m):
        return m[1] + str(totals[m[2]])

    html = re.sub(r'(data-total="(\w+)">)\d*', count, html)
    replace(r'(<div class="meter" aria-hidden="true">).*?(</div>)',
            f'<i style="flex:{totals["public"]}"></i><i style="flex:{totals["quiet"]}"></i>')
    replace(r'(id="quiet-count">)\d+(</span>)', totals["quiet"])
    replace(r'(id="count" role="status" tabindex="-1">).*?( reviews match)',
            f'{len(rows)} of {len(rows)}')
    replace(r'(<meta name="description" content=").*?(">)',
            f'Explore {totals["merged"]} of my merged PRs across {totals["projects"]} open-source projects '
            f'and {totals["all"]} code reviews. Contributors confirmed or acted on '
            f'{totals["direct"]} of my {totals["public"]} public reviews.')
    return html


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source = PAGE.read_text(encoding="utf-8")
    updated = render(source)
    if updated != source:
        if args.check:
            parser.error("Stale summary. Run python tools/portfolio_stats.py")
        PAGE.write_bytes(updated.encode("utf-8"))
