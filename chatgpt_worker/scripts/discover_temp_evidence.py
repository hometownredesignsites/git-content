#!/usr/bin/env python3
"""Find temp evidence packages matching current, unexpired private claims."""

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


ACTIVE_STATUSES = {"claimed", "generating", "validating"}
EPOCH_RE = re.compile(r"epoch-([1-9][0-9]*)\Z")


def discover(private_root: Path, evidence_root: Path, private_commit: str,
             evidence_commit: str, now: datetime | None = None) -> dict[str, list[dict[str, object]]]:
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    jobs_root = private_root / "private_automation/queue/generation/jobs"
    matches: list[dict[str, object]] = []
    evidence_base = evidence_root / "evidence"
    if not evidence_base.is_dir():
        return {"include": matches}

    for manifest_path in sorted(evidence_base.glob("*/epoch-*/manifest.json")):
        if not manifest_path.is_symlink() and not manifest_path.is_file():
            continue
        job_id = manifest_path.parent.parent.name
        epoch_match = EPOCH_RE.fullmatch(manifest_path.parent.name)
        if not epoch_match:
            continue
        try:
            UUID(job_id)
            epoch = int(epoch_match.group(1))
            job = json.loads((jobs_root / f"{job_id}.json").read_text(encoding="utf-8"))
            claim = job.get("claim") if isinstance(job, dict) else None
            if (job.get("job_id") != job_id or job.get("claim_epoch") != epoch
                    or job.get("status") not in ACTIVE_STATUSES or not isinstance(claim, dict)
                    or not isinstance(claim.get("worker_id"), str) or not claim["worker_id"]
                    or parse_utc(claim.get("lease_expires_at_utc")) <= now):
                continue
            manifest_digest = ("invalid" if manifest_path.is_symlink()
                               else hashlib.sha256(manifest_path.read_bytes()).hexdigest())
        except (OSError, json.JSONDecodeError, ValueError, TypeError, AttributeError, PurgeError):
            # A malformed manifest for the live claim must still reach the verifier and fail
            # visibly. A malformed job cannot establish that this is a current claim.
            continue
        matches.append({
            "job_id": job_id,
            "claim_epoch": epoch,
            "worker_id": claim["worker_id"],
            "manifest_sha256": manifest_digest,
            "private_commit": private_commit,
            "evidence_commit": evidence_commit,
        })
    return {"include": matches}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-root", required=True, type=Path)
    parser.add_argument("--evidence-root", required=True, type=Path)
    parser.add_argument("--private-commit", required=True)
    parser.add_argument("--evidence-commit", required=True)
    parser.add_argument("--github-output", required=True, type=Path)
    args = parser.parse_args()
    try:
        matrix = discover(args.private_root, args.evidence_root, args.private_commit,
                          args.evidence_commit)
        encoded = json.dumps(matrix, separators=(",", ":"))
        with args.github_output.open("a", encoding="utf-8", newline="\n") as output:
            output.write(f"matrix={encoded}\n")
            output.write(f"has_work={'true' if matrix['include'] else 'false'}\n")
    except (OSError, PurgeError, ValueError, TypeError) as error:
        print(f"Temp evidence discovery failed: {error}", file=sys.stderr)
        return 1
    print(f"Discovered {len(matrix['include'])} active evidence package(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
