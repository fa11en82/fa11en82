"""Rewrites the Recent releases list in README.md from the GitHub releases of the repos below."""
import json, os, re, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

REPOS = ["shelfkeeper", "mediux-team/aura-kometa-handoff", "kometa-base", "helpful-scripts"]   # owner/repo = stable releases elsewhere
OWNER, COUNT = "fa11en82", 8
START, END = "<!-- releases:start -->", "<!-- releases:end -->"


def get(url):
    h = {"Accept": "application/vnd.github+json", "User-Agent": "profile-releases"}
    if os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30).read())


def headline(body):
    """The first bold phrase of the notes, else their first line (GitHub's compare link skipped)."""
    lines = [l.strip() for l in (body or "").splitlines()
             if l.strip() and not re.match(r"[*_]*(full changelog|full changes|released )", l.strip("-* ").lower())]
    m = re.match(r"[-*\s]*\*\*(.+?)\*\*", lines[0]) if lines else None
    text = m.group(1) if m else (re.sub(r"^[-*]\s+", "", lines[0]) if lines else "")
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text).strip()
    text = re.split(r"(?<=[.!?])\s", text)[0].rstrip(".:")
    return text[:120] + ("…" if len(text) > 120 else "")


def full(repo):
    return repo if "/" in repo else f"{OWNER}/{repo}"


def changelog_dates(repo):
    """version -> date from the repo's CHANGELOG.md headings ('## 1.2.3 (2026-12-16)')."""
    try:
        h = {"User-Agent": "profile-releases"}
        url = f"https://raw.githubusercontent.com/{full(repo)}/HEAD/CHANGELOG.md"
        text = urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30).read().decode()
    except Exception:
        return {}
    return {m.group(1): m.group(2) for m in re.finditer(r"^##\s+v?([\d.]+)\D[^\n]*?\((\d{4}-\d{2}-\d{2})\)", text, re.M)}


def local_day(stamp):
    """GitHub's UTC timestamp as a date in the owner's time zone (TZ_NAME secret), else UTC."""
    t = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    try:
        t = t.astimezone(ZoneInfo(os.environ.get("TZ_NAME") or "UTC"))
    except Exception:
        pass
    return t.strftime("%Y-%m-%d")


def released(r, dates):
    m = re.search(r"Released (\d{4}-\d{2}-\d{2})", r.get("body") or "")
    return m.group(1) if m else dates.get(r["tag_name"].lstrip("v")) or local_day(r["published_at"])


rows = []
for repo in REPOS:
    dates = changelog_dates(repo)
    for r in get(f"https://api.github.com/repos/{full(repo)}/releases?per_page=10"):
        if r.get("draft") or r.get("prerelease"):
            continue
        rows.append((released(r, dates), r["published_at"], repo.split("/")[-1], r["tag_name"], r["html_url"], headline(r.get("body"))))
rows.sort(reverse=True)
lines = [f"- `{d}` **[{repo} {tag}]({url})**" + (f": {h}" if h else "") for d, _, repo, tag, url, h in rows[:COUNT]]
readme = open("README.md", encoding="utf-8").read()
new = re.sub(re.escape(START) + r".*?" + re.escape(END), START + "\n" + "\n".join(lines) + "\n" + END, readme, flags=re.S)
if new != readme:
    open("README.md", "w", encoding="utf-8").write(new)
    print("README.md updated")
else:
    print("no change")
