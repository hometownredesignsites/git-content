#!/usr/bin/env python3
"""Expire seven-day evidence from a dedicated private temp branch.

The branch is intentionally rewritten to a single snapshot after expired
entries are removed. This bounds reachable history; GitHub may retain
unreachable objects until its own garbage collection runs.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
from uuid import UUID


class PurgeError(RuntimeError):
    pass


def git(repo: Path, *args: str, check: bool = True) -> str:
    result = subprocess.run(["git", *args], cwd=repo, text=True, encoding="utf-8",
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if check and result.returncode:
        raise PurgeError("Git operation failed; private data and command output are withheld.")
    return result.stdout.strip()


def parse_utc(value: object) -> datetime:
    if not isinstance(value, str):
        raise PurgeError("Evidence manifest timestamp is missing.")
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise PurgeError("Evidence manifest timestamp is invalid.") from error
    if stamp.tzinfo is None:
        raise PurgeError("Evidence manifest timestamp must include a timezone.")
    return stamp.astimezone(timezone.utc)


def validate_entry(root: Path, manifest_path: Path) -> tuple[Path, datetime]:
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PurgeError("A temp evidence manifest is missing or invalid.") from error
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise PurgeError("A temp evidence manifest has an unsupported schema.")
    try:
        UUID(data["job_id"])
        epoch = data["claim_epoch"]
    except (KeyError, ValueError, TypeError) as error:
        raise PurgeError("A temp evidence manifest has invalid identity fields.") from error
    if isinstance(epoch, bool) or not isinstance(epoch, int) or epoch < 1:
        raise PurgeError("A temp evidence manifest has an invalid claim epoch.")
    base = root / "evidence" / data["job_id"] / f"epoch-{epoch}"
    if manifest_path.resolve() != (base / "manifest.json").resolve():
        raise PurgeError("A temp evidence manifest is outside its job and epoch path.")
    created = parse_utc(data.get("created_at_utc"))
    expires = parse_utc(data.get("expires_at_utc"))
    if expires != created + timedelta(days=7):
        raise PurgeError("Evidence expiry must be exactly seven days after creation.")
    files = data.get("files")
    if not isinstance(files, list) or not files:
        raise PurgeError("Evidence manifest must list its files.")
    for item in files:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise PurgeError("Evidence manifest file entries are invalid.")
        rel = Path(item["path"])
        if rel.is_absolute() or ".." in rel.parts or rel.parts[:3] != ("evidence", data["job_id"], f"epoch-{epoch}"):
            raise PurgeError("Evidence manifest contains an unsafe path.")
        target = root / rel
        if target.is_symlink() or not target.is_file():
            raise PurgeError("Evidence manifest references a missing or unsafe file.")
    return base, expires


def purge(repo: Path, now: datetime | None = None) -> int:
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    ref = git(repo, "ls-remote", "--heads", "origin", "refs/heads/temp", check=False)
    if not ref:
        return 0
    expected = ref.split()[0]
    git(repo, "fetch", "--quiet", "origin", "+refs/heads/temp:refs/remotes/origin/temp")
    git(repo, "switch", "--quiet", "--force-create", "temp", "refs/remotes/origin/temp")
    root = repo.resolve()
    evidence = root / "evidence"
    if evidence.is_symlink():
        raise PurgeError("Temp evidence root cannot be a symbolic link.")
    unexpected = [p.name for p in root.iterdir() if p.name != "evidence" and p.name != ".git"]
    if unexpected:
        raise PurgeError("The temp branch may contain only its evidence tree.")
    manifests = sorted(evidence.glob("*/epoch-*/manifest.json")) if evidence.exists() else []
    expired: list[Path] = []
    for path in manifests:
        base, expiry = validate_entry(root, path)
        if expiry <= now:
            expired.append(base)
    has_evidence = evidence.exists()
    git(repo, "switch", "--orphan", "temp-retention-snapshot")
    if has_evidence:
        git(repo, "checkout", "refs/remotes/origin/temp", "--", "evidence")
    for base in expired:
        for child in sorted(base.rglob("*"), reverse=True):
            if child.is_symlink():
                raise PurgeError("Temp evidence cannot contain symbolic links.")
            if child.is_file():
                child.unlink()
            elif child.is_dir():
                child.rmdir()
        base.rmdir()
    if evidence.exists():
        git(repo, "add", "--", "evidence")
    git(repo, "-c", "user.name=ChatGPT Evidence Retention", "-c",
        "user.email=chatgpt-evidence-retention@users.noreply.github.com",
        "commit", "--allow-empty", "--quiet", "-m", "retention: prune expired temp evidence")
    pushed = subprocess.run(["git", "push", "origin", f"--force-with-lease=refs/heads/temp:{expected}",
                             "HEAD:refs/heads/temp"], cwd=repo, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if pushed.returncode:
        raise PurgeError("Temp branch advanced during cleanup; no overwrite was applied.")
    return len(expired)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    args = parser.parse_args()
    try:
        count = purge(args.repo)
    except (PurgeError, OSError) as error:
        print(f"Temp evidence cleanup failed: {error}", file=sys.stderr)
        return 1
    print(f"Expired evidence entries removed: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
