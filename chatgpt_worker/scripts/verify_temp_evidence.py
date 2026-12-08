#!/usr/bin/env python3
"""Verify temp evidence against the live assignment and global lock."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys
from uuid import UUID

from chatgpt_worker.scripts.purge_temp_evidence import PurgeError, parse_utc


def evidence_byte_count(item: dict[str, object], rel: PurePosixPath) -> int:
    """Read the supported evidence size key and reject invalid values."""
    value = item.get("bytes", item.get("byte_count"))
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise PurgeError(f"Evidence manifest has an invalid byte count for {rel}.")
    return value


def verify(private_root: Path, evidence_root: Path, job_id: str, lock_id: str,
           now: datetime | None = None, expected_manifest_sha256: str | None = None) -> None:
    UUID(job_id)
    UUID(lock_id)
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    inbox = private_root / "private_automation/queue/generation/current-todo"
    try:
        assignment = json.loads((inbox / "assignment.json").read_text(encoding="utf-8"))
        lock = json.loads((inbox / "in-progress.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PurgeError("The current assignment or in-progress lock is missing or invalid.") from error
    if (assignment.get("status") != "assigned" or assignment.get("job_id") != job_id
            or lock.get("job_id") != job_id or lock.get("lock_id") != lock_id):
        raise PurgeError("Evidence does not match the current assignment and in-progress lock.")
    job_path = private_root / "private_automation/queue/generation/jobs" / f"{job_id}.json"
    try:
        job = json.loads(job_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PurgeError("The matching generation job is missing or invalid.") from error
    if not isinstance(job, dict) or job.get("job_id") != job_id or job.get("status") != "assigned":
        raise PurgeError("The generation job is no longer assigned for verification.")
    base = evidence_root / "evidence" / job_id / f"lock-{lock_id}"
    manifest_path = base / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise PurgeError("Temp evidence manifest is missing or unsafe.")
    try:
        manifest_bytes = manifest_path.read_bytes()
        manifest = json.loads(manifest_bytes)
    except (OSError, json.JSONDecodeError) as error:
        raise PurgeError("Temp evidence manifest is missing or invalid.") from error
    if not isinstance(manifest, dict):
        raise PurgeError("Temp evidence manifest must be an object.")
    if expected_manifest_sha256 and hashlib.sha256(manifest_bytes).hexdigest() != expected_manifest_sha256:
        raise PurgeError("Temp evidence changed after discovery.")
    if manifest.get("schema_version") != 1 or manifest.get("job_id") != job_id or manifest.get("lock_id") != lock_id:
        raise PurgeError("Temp evidence manifest does not match the current lock.")
    created, expires = parse_utc(manifest.get("created_at_utc")), parse_utc(manifest.get("expires_at_utc"))
    if created > now or expires <= now or expires != created + timedelta(days=7):
        raise PurgeError("Evidence expiry must be exactly seven days after creation.")
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        raise PurgeError("Evidence manifest has no file entries.")
    found_qa = False
    for item in files:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise PurgeError("Evidence manifest file entry is invalid.")
        rel = PurePosixPath(item["path"])
        if rel.is_absolute() or ".." in rel.parts or rel.parts[:3] != ("evidence", job_id, f"lock-{lock_id}"):
            raise PurgeError("Evidence manifest contains an unsafe path.")
        target = evidence_root.joinpath(*rel.parts)
        if target.is_symlink() or not target.is_file():
            raise PurgeError("Evidence file is missing or unsafe.")
        content = target.read_bytes()
        expected_bytes = evidence_byte_count(item, rel)
        if expected_bytes != len(content):
            raise PurgeError(
                f"Evidence byte count mismatch for {rel}: manifest {expected_bytes}, actual {len(content)}."
            )
        expected_sha256 = item.get("sha256")
        actual_sha256 = hashlib.sha256(content).hexdigest()
        if expected_sha256 != actual_sha256:
            raise PurgeError(f"Evidence SHA-256 mismatch for {rel}.")
        if rel.name == "native-qa.json":
            qa = json.loads(content)
            found_qa = isinstance(qa, dict) and qa.get("job_id") == job_id and qa.get("lock_id") == lock_id and qa.get("native_qa_status") == "PASS"
    if not found_qa:
        raise PurgeError("Evidence package lacks a matching passing native QA report.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-root", required=True, type=Path)
    parser.add_argument("--evidence-root", required=True, type=Path)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--lock-id", required=True)
    parser.add_argument("--expected-manifest-sha256")
    args = parser.parse_args()
    try:
        verify(args.private_root, args.evidence_root, args.job_id, args.lock_id,
               expected_manifest_sha256=args.expected_manifest_sha256)
    except (PurgeError, OSError, ValueError, TypeError, KeyError) as error:
        print(f"Evidence verification failed: {error}", file=sys.stderr)
        return 1
    print("Private evidence matches the live assignment and lock.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
