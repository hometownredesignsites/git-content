#!/usr/bin/env python3
"""Manually verify an explicitly selected synthetic package from private temp."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import tempfile
from uuid import UUID

from chatgpt_worker.scripts.purge_temp_evidence import PurgeError
from chatgpt_worker.scripts.verify_temp_evidence import verify


def verify_synthetic(evidence_root: Path, job_id: str, epoch: int) -> str:
    UUID(job_id)
    if epoch < 1:
        raise PurgeError("Synthetic claim epoch must be positive.")
    base = evidence_root / "evidence" / job_id / f"epoch-{epoch}"
    claim_path = base / "synthetic-claim.json"
    manifest_path = base / "manifest.json"
    if (claim_path.is_symlink() or manifest_path.is_symlink()
            or not claim_path.is_file() or not manifest_path.is_file()):
        raise PurgeError("Selected temp package lacks safe synthetic claim or manifest files.")
    try:
        claim = json.loads(claim_path.read_bytes())
        manifest_bytes = manifest_path.read_bytes()
        manifest = json.loads(manifest_bytes)
    except (OSError, json.JSONDecodeError) as error:
        raise PurgeError("Selected synthetic claim or manifest is invalid.") from error
    if (not isinstance(claim, dict) or claim.get("synthetic") is not True
            or claim.get("job_id") != job_id or claim.get("claim_epoch") != epoch
            or not isinstance(claim.get("worker_id"), str) or not claim["worker_id"].strip()):
        raise PurgeError("Selected claim is not an explicitly marked matching synthetic claim.")
    if (not isinstance(manifest, dict) or manifest.get("job_id") != job_id
            or manifest.get("claim_epoch") != epoch):
        raise PurgeError("Selected manifest identity does not match the requested synthetic claim.")

    with tempfile.TemporaryDirectory(prefix="synthetic-evidence-claim-") as temp:
        private_root = Path(temp)
        job_dir = private_root / "private_automation/queue/generation/jobs"
        job_dir.mkdir(parents=True)
        job = {
            "job_id": job_id,
            "claim_epoch": epoch,
            "status": "generating",
            "claim": {
                "worker_id": claim["worker_id"],
                "lease_expires_at_utc": claim.get("lease_expires_at_utc"),
            },
        }
        (job_dir / f"{job_id}.json").write_text(
            json.dumps(job), encoding="utf-8"
        )
        digest = hashlib.sha256(manifest_bytes).hexdigest()
        verify(
            private_root,
            evidence_root,
            job_id,
            epoch,
            claim["worker_id"],
            datetime.now(timezone.utc),
            digest,
        )
    return digest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", required=True, type=Path)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--claim-epoch", required=True, type=int)
    args = parser.parse_args()
    try:
        digest = verify_synthetic(args.evidence_root, args.job_id, args.claim_epoch)
    except (PurgeError, OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(1, f"Synthetic temp evidence verification failed: {error}\n")
    print(
        "Synthetic temp evidence verification passed; "
        f"job_id={args.job_id} epoch={args.claim_epoch} manifest_sha256={digest}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
