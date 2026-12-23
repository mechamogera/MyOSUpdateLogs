"""Read-only worktree checks. Repeat --candidate PATH for the intended Git changes.

Exit 0: automated checks passed, 1: review findings, 2: incomplete check.
Output includes filenames. Keep it local even when no findings are reported.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = re.compile(
    r"private|archive|audit|original|secret|credential|password|token|"
    r"\.env(?:\.|$)|非公開|原本|監査|未加工|未サニタイズ|秘密", re.I)
TOOLS = {
    "assets/js/search.js",
    "search.json",
    "scripts/check_repository.py",
    "tests/test_check_repository.py",
    ".agents/skills/myos-update/SKILL.md",
}
LINK = re.compile(r"\]\((?:\./)?(raw/[^)#?\s]+\.md)(?:[?#][^)]*)?\)")


def git_paths(*args):
    result = subprocess.run(
        ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args, "-z"],
        cwd=ROOT, check=True, capture_output=True)
    return {os.fsdecode(p) for p in result.stdout.split(b"\0") if p}


def show(label, paths):
    print(f"{label}: {len(paths)}")
    for path in sorted(paths):
        print("  " + json.dumps(path, ensure_ascii=False))


def changes(candidates, errors):
    diff = ("diff", "--name-only", "--no-renames", "--no-ext-diff", "--no-textconv")
    staged = git_paths(*diff, "--cached")
    modified = git_paths(*diff)
    new = git_paths("ls-files", "--others", "--exclude-standard")
    show("Unstaged tracked", modified)
    show("Untracked", new)
    show("Staged", staged)
    paths = staged | modified | new
    if candidates is None:
        print("[MANUAL] No candidate list supplied. Staged match unverified.")
    else:
        intended = set(candidates)
        paths |= intended
        errors["Candidate missing from stage"] = intended - staged
        errors["Unexpected staged path"] = staged - intended
    errors["Staged path differs in worktree"] = staged & (modified | new)
    errors["Possible private material (name only)"] = {p for p in paths if PRIVATE.search(p)}
    errors["Unexpected path or format"] = {
        p for p in paths if p not in TOOLS and p != "_config.yml"
        and not re.fullmatch(r"(?:raw/)?[^./][^/]*\.md", p)
        and not re.fullmatch(r"_layouts/[^/]+\.html", p)}
    for p in paths:
        current = ROOT
        for part in Path(p).parts:
            current /= part
            if current.is_symlink():
                errors.setdefault("Symlink", set()).add(p)
                break


def read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError
    return path.read_text(encoding="utf-8")


def permalink(path):
    lines = read(path).splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        return None
    keys = [s for s in lines[1:lines.index("---", 1)] if re.match(r"^permalink\s*:", s)]
    if len(keys) == 1:
        match = re.fullmatch(r"""permalink\s*:\s*(['"]?)(/[^/'"\s?#][^'"\s?#]*)\1\s*""", keys[0])
        if match:
            return match[2]
    return None


def structure(errors):
    raw = ROOT / "raw"
    if raw.is_symlink() or not raw.is_dir():
        raise ValueError
    urls = {}
    for p in raw.iterdir():
        if p.suffix != ".md":
            errors.setdefault("Unexpected Raw entry", set()).add(f"raw/{p.name}")
        else:
            urls[f"raw/{p.name}"] = permalink(p)
    counts = Counter(urls.values())
    errors["Missing or invalid permalink"] = {p for p, url in urls.items() if not url}
    errors["Duplicate permalink"] = {p for p, url in urls.items() if url and counts[url] > 1}
    home = read(ROOT / "README.md")
    ice = LINK.findall(read(ROOT / "icebox.md"))
    links = LINK.findall(home)
    sections = re.split(r"^### 3\. アップデートログ[^\n]*$", home, flags=re.M)
    if len(sections) != 2:
        raise ValueError
    section = re.split(r"^#{1,3} ", sections[1], flags=re.M)[0]
    latest = [p for line in section.splitlines() if re.match(r"^\s*[-*+] ", line)
              for p in LINK.findall(line)]
    print(f"Raw: {len(urls)}, valid unique permalinks: {len(set(urls.values()) - {None})}")
    print(f"Latest: {len(latest)}/8, other README links: {len(links)-len(latest)}, Icebox: {len(ice)}")
    if not latest or len(latest) > 8:
        errors["Empty or oversized latest list"] = {"README.md"}
    errors["README and Icebox overlap"] = set(links) & set(ice)
    errors["Duplicate index entry"] = {p for group in (links, ice)
                                       for p, n in Counter(group).items() if n > 1}
    indexed = set(links + ice)
    errors["Unindexed Raw"] = urls.keys() - indexed
    errors["Missing Raw target"] = indexed - urls.keys()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", action="append", metavar="PATH",
                        help="repository-relative path, including deletions")
    args = parser.parse_args()
    print("[MANUAL] Privacy, context and publication approval remain unverified.")
    errors = {}
    try:
        if any(os.environ.get(k) for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")):
            raise ValueError
        if not (ROOT / ".git").exists():
            raise ValueError
        if args.candidate:
            for p in args.candidate:
                if not p or Path(p).is_absolute() or ".." in Path(p).parts or str(Path(p)) != p:
                    raise ValueError
        changes(args.candidate, errors)
        structure(errors)
    except (OSError, ValueError, subprocess.CalledProcessError):
        print("[ERROR] Incomplete check. Verify Git, paths, encoding and index headings.")
        return 2
    for label, paths in errors.items():
        if paths:
            show("[REVIEW] " + label, paths)
    if any(errors.values()):
        return 1
    print("[PASS] Automated worktree checks only. No publication decision.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
