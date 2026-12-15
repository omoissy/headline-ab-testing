"""Fail if any commit in a range has an unexpected author or a co-author trailer.

    python scripts/check_commits.py BASE_SHA..HEAD_SHA

Run in CI on every pull request, so the rule is enforced rather than remembered.
"""
import subprocess
import sys

ALLOWED_AUTHORS = {
    "omoissy <omoissy@users.noreply.github.com>",
    "dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>",
}


def main(rev_range: str) -> int:
    log = subprocess.run(["git", "log", "--format=%H%x1f%an <%ae>%x1f%B%x1e", rev_range],
                         capture_output=True, text=True, check=True).stdout
    problems = []
    for entry in filter(str.strip, log.split("\x1e")):
        sha, author, body = entry.strip().split("\x1f", 2)
        if author not in ALLOWED_AUTHORS:
            problems.append(f"{sha[:7]}: author {author!r} is not one of {sorted(ALLOWED_AUTHORS)}")
        if any(line.lower().startswith("co-authored-by:") for line in body.splitlines()):
            problems.append(f"{sha[:7]}: has a Co-authored-by trailer")
    for p in problems:
        print(p)
    print(f"checked {rev_range}: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
