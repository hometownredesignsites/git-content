#!/usr/bin/env python3
"""Find evidence packages matching the one live in-progress lock."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
from uuid import UUID

from chatgpt_worker.scripts.purge_temp_evidence import PurgeError, parse_utc


LOCK_RE = re.compile(r"lock-([0-9a-f-]{36})\Z")


def discover(private_root: Path, evidence_root: Path, private_commit: str,
             evidence_commit: str, now: datetime | None = None) -> dict[str, list[dict[str, object]]]:
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    inbox = private_root / "private_automation/queue/generation/current-todo"
    try:
        assignment = json.loads((inbox / "assignment.json").read_text(encoding="utf-8"))
        lock = json.loads((inbox / "in-progress.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"include": []}
    job_id, lock_id = assignment.get("job_id"), lock.get("lock_id")
    if (assignment.get("status") != "assigned" or lock.get("job_id") != job_id
            or not isinstance(job_id, str) or not isinstance(lock_id, str)):
        return {"include": []}
    try:
        UUID(job_id)
        UUID(lock_id)
        if parse_utc(lock.get("expires_at_utc")) <= now:
            return {"include": []}
    except (PurgeError, ValueError, TypeError):
        return {"include": []}
    manifest_path = evidence_root / "evidence" / job_id / f"lock-{lock_id}" / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        return {"include": []}
    digest = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    return {"include": [{"job_id": job_id, "lock_id": lock_id,
                          "worker_id": lock.get("worker_id", ""),
                          "manifest_sha256": digest, "private_commit": private_commit,
                          "evidence_commit": evidence_commit}]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-root", required=True, type=Path)
    parser.add_argument("--evidence-root", required=True, type=Path)
    parser.add_argument("--private-commit", required=True)
    parser.add_argument("--evidence-commit", required=True)
    parser.add_argument("--github-output", required=True, type=Path)
    args = parser.parse_args()
    try:
        matrix = discover(args.private_root, args.evidence_root, args.private_commit, args.evidence_commit)
        encoded = json.dumps(matrix, separators=(",", ":"))
        with args.github_output.open("a", encoding="utf-8", newline="\n") as output:
            output.write(f"matrix={encoded}\n")
            output.write(f"has_work={'true' if matrix['include'] else 'false'}\n")
    except (OSError, PurgeError, ValueError, TypeError) as error:
        print(f"Temp evidence discovery failed: {error}", file=sys.stderr)
        return 1
    print(f"Discovered {len(matrix['include'])} live evidence package(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
