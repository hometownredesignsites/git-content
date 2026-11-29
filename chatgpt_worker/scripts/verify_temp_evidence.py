#!/usr/bin/env python3
"""Fail closed unless a temp evidence package matches the live private claim."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
from uuid import UUID

from chatgpt_worker.scripts.purge_temp_evidence import PurgeError, parse_utc


def verify(private_root: Path, evidence_root: Path, job_id: str, epoch: int, worker_id: str,
           now: datetime | None = None, expected_manifest_sha256: str | None = None) -> None:
    UUID(job_id)
    if epoch < 1 or not worker_id:
        raise PurgeError("Evidence claim identity is invalid.")
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    jobs = private_root / "private_automation/queue/generation/jobs" / f"{job_id}.json"
    try:
        job = json.loads(jobs.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PurgeError("Private generation job is missing or invalid.") from error
    if not isinstance(job, dict):
        raise PurgeError("Private generation job is missing or invalid.")
    claim = job.get("claim")
    if (job.get("job_id") != job_id or job.get("claim_epoch") != epoch
            or job.get("status") not in {"claimed", "generating", "validating"}
            or not isinstance(claim, dict) or claim.get("worker_id") != worker_id
            or parse_utc(claim.get("lease_expires_at_utc")) <= now):
        raise PurgeError("Evidence does not match the current unexpired worker claim.")
    base = evidence_root / "evidence" / job_id / f"epoch-{epoch}"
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
    if (expected_manifest_sha256 is not None
            and hashlib.sha256(manifest_bytes).hexdigest() != expected_manifest_sha256):
        raise PurgeError("Temp evidence changed after the scheduled verifier discovered it.")
    if (manifest.get("schema_version") != 1 or manifest.get("job_id") != job_id
            or manifest.get("claim_epoch") != epoch):
        raise PurgeError("Temp evidence manifest does not match this claim.")
    created = parse_utc(manifest.get("created_at_utc"))
    expires = parse_utc(manifest.get("expires_at_utc"))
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
        if rel.is_absolute() or ".." in rel.parts or rel.parts[:3] != ("evidence", job_id, f"epoch-{epoch}"):
            raise PurgeError("Evidence manifest contains an unsafe path.")
        target = evidence_root.joinpath(*rel.parts)
        if target.is_symlink() or not target.is_file():
            raise PurgeError("Evidence file is missing or unsafe.")
        content = target.read_bytes()
        if (item.get("bytes") != len(content) or item.get("sha256") != hashlib.sha256(content).hexdigest()):
            raise PurgeError("Evidence file bytes or digest do not match the manifest.")
        if rel.name == "native-qa.json":
            qa = json.loads(content)
            if not isinstance(qa, dict):
                raise PurgeError("Native QA evidence must be a JSON object.")
            found_qa = (qa.get("job_id") == job_id and qa.get("claim_epoch") == epoch
                        and qa.get("native_qa_status") == "PASS")
    if not found_qa:
        raise PurgeError("Evidence package lacks a matching passing native QA report.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-root", required=True, type=Path)
    parser.add_argument("--evidence-root", required=True, type=Path)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--claim-epoch", required=True, type=int)
    parser.add_argument("--worker-id", required=True)
    parser.add_argument("--expected-manifest-sha256")
    args = parser.parse_args()
    try:
        verify(args.private_root, args.evidence_root, args.job_id, args.claim_epoch,
               args.worker_id, expected_manifest_sha256=args.expected_manifest_sha256)
    except (PurgeError, OSError, ValueError, TypeError, KeyError) as error:
        print(f"Evidence verification failed: {error}", file=sys.stderr)
        return 1
    print("Private evidence matches the current claim and manifest.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
