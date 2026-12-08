#!/usr/bin/env python3
"""Verify uploaded candidates and evidence, then complete the fenced job."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chatgpt_worker.git_store import GitJobStore, GitStoreError  # noqa: E402
from chatgpt_worker.queue import FINAL_FILES, QueueConflict  # noqa: E402
from chatgpt_worker.scripts.purge_temp_evidence import PurgeError  # noqa: E402
from chatgpt_worker.scripts.verify_temp_evidence import (  # noqa: E402
    evidence_byte_count,
    verify as verify_evidence,
)

REQUIRED_CHECKS = {"exact_saved_bytes_and_static_requirements", "browser_viewport_and_interaction_matrix",
                   "rendered_template_credits_absent"}


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise QueueConflict("Uploaded native QA evidence is missing or invalid.") from error
    if not isinstance(value, dict):
        raise QueueConflict("Uploaded native QA evidence must be an object.")
    return value


def source_host(value: str) -> str:
    parsed = urlsplit(value if "://" in value else "https://" + value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise QueueConflict("QA source URL is invalid.")
    return parsed.hostname.lower().removeprefix("www.")


def qa_candidates(report: dict) -> dict[str, dict]:
    raw = report.get("candidate_results")
    if report.get("finished_checks") is not True or not isinstance(raw, list):
        raise QueueConflict("Native QA is missing its completed candidate results.")
    found: dict[str, dict] = {}
    for entry in raw:
        if not isinstance(entry, dict):
            raise QueueConflict("Native QA candidate result is invalid.")
        slot = entry.get("slot_id", entry.get("template", entry.get("slot")))
        if slot not in FINAL_FILES or slot in found:
            raise QueueConflict("Native QA must identify Forty, Landed, and Story exactly once.")
        if (entry.get("status") != "PASS" or entry.get("static_check_status") != "PASS"
                or entry.get("failures") != [] or entry.get("static_errors") != []):
            raise QueueConflict(f"Native QA did not pass for {slot}.")
        viewports = entry.get("viewports")
        if (not isinstance(viewports, list)
                or {item.get("name") for item in viewports if isinstance(item, dict)} != {"desktop", "tablet", "mobile"}
                or any(item.get("status") != "PASS" or item.get("errors") != []
                       for item in viewports if isinstance(item, dict))):
            raise QueueConflict(f"Native QA viewport results are incomplete for {slot}.")
        checks = entry.get("checks")
        passing = {item.get("name") for item in checks if isinstance(item, dict) and item.get("status") == "PASS"} if isinstance(checks, list) else set()
        if not REQUIRED_CHECKS.issubset(passing):
            raise QueueConflict(f"Native QA is missing a required passing check for {slot}.")
        found[slot] = entry
    if set(found) != set(FINAL_FILES):
        raise QueueConflict("Native QA must include all three candidates.")
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-root", required=True, type=Path)
    parser.add_argument("--evidence-root", required=True, type=Path)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--lock-id", required=True)
    parser.add_argument("--expected-manifest-sha256", required=True)
    args = parser.parse_args()
    try:
        verify_evidence(args.private_root, args.evidence_root, args.job_id, args.lock_id,
                        expected_manifest_sha256=args.expected_manifest_sha256)
        private_job_path = args.private_root / "private_automation/queue/generation/jobs" / f"{args.job_id}.json"
        job = read_json(private_job_path)
        row = job.get("row") if isinstance(job.get("row"), dict) else {}
        qa_path = args.evidence_root / "evidence" / args.job_id / f"lock-{args.lock_id}" / "native-qa.json"
        qa_bytes = qa_path.read_bytes()
        qa = read_json(qa_path)
        if qa.get("job_id") != args.job_id or qa.get("lock_id") != args.lock_id:
            raise QueueConflict("Native QA provenance does not match the current lock.")
        if qa.get("native_qa_status") != "PASS":
            raise QueueConflict("Native QA did not pass.")
        expected_url = str(row.get("website", "")).strip()
        source_url = qa.get("source_url")
        if not expected_url or not isinstance(source_url, str) or source_host(expected_url) != source_host(source_url):
            raise QueueConflict("Native QA source does not match the queued customer website.")

        candidates = qa_candidates(qa)

        result_slug = job.get("result_slug")
        if not isinstance(result_slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", result_slug):
            raise QueueConflict("The queued result slug is invalid.")
        run_path = f"results/{result_slug}/run-{args.job_id}-lock-{args.lock_id}"
        candidate_records = {}
        for slot, filename in FINAL_FILES.items():
            entry = candidates.get(slot)
            if not isinstance(entry, dict) or entry.get("qa_status", entry.get("status")) != "PASS":
                raise QueueConflict(f"Native QA does not report PASS for {slot}.")
            reported_filename = entry.get("filename", entry.get("final_path", entry.get("path")))
            if not isinstance(reported_filename, str) or Path(reported_filename).name != filename:
                raise QueueConflict(f"Native QA names an unexpected file for {slot}.")
            target = args.private_root / run_path / filename
            if target.is_symlink() or not target.is_file():
                raise QueueConflict(f"Uploaded candidate {filename} is missing or unsafe.")
            payload = target.read_bytes()
            digest = hashlib.sha256(payload).hexdigest()
            byte_count = entry.get("bytes", entry.get("byte_count"))
            if byte_count != len(payload) or entry.get("sha256") != digest:
                raise QueueConflict(f"Uploaded candidate {filename} does not match the native QA digest.")
            candidate_records[slot] = {"filename": filename, "bytes": len(payload), "sha256": digest,
                                       "qa_status": "PASS"}

        evidence_base = args.evidence_root / "evidence" / args.job_id / f"lock-{args.lock_id}"
        manifest_bytes = (evidence_base / "manifest.json").read_bytes()
        manifest = json.loads(manifest_bytes)
        created = manifest["created_at_utc"]
        expires = manifest["expires_at_utc"]
        files = manifest.get("files")
        if not isinstance(files, list):
            raise QueueConflict("Evidence manifest file list is invalid.")
        store = GitJobStore("https://github.com/hometownredesignsites/git-content-private.git", "chatgpt-worker")
        commit = subprocess.run(["git", "-C", str(args.private_root), "rev-parse", "HEAD"],
                                check=True, capture_output=True, text=True).stdout.strip()
        result = {
            "run_path": run_path,
            "lock_id": args.lock_id,
            "qa_status": "PASS",
            "evidence_policy": "private_temp_branch_7d",
            "artifact_commit": commit,
            "qa_evidence": {"filename": "evidence/native-qa.json", "bytes": len(qa_bytes),
                            "sha256": hashlib.sha256(qa_bytes).hexdigest()},
            "evidence_temp": {
                "branch": "temp",
                "path": f"evidence/{args.job_id}/lock-{args.lock_id}",
                "lock_id": args.lock_id,
                "created_at_utc": created,
                "expires_at_utc": expires,
                "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
                "file_count": len(files),
                "total_bytes": sum(
                    evidence_byte_count(item, PurePosixPath(str(item.get("path", ""))))
                    for item in files
                ),
            },
            "candidates": candidate_records,
        }
        completed = store.complete_job(args.job_id, args.lock_id, result, datetime.now(timezone.utc))
        print(json.dumps({"status": "completed", "job_id": args.job_id,
                          "lock_id": args.lock_id, "handoff": completed["handoff"]["status"]}, sort_keys=True))
        return 0
    except (OSError, ValueError, TypeError, KeyError, subprocess.CalledProcessError,
            QueueConflict, PurgeError, GitStoreError) as error:
        print(f"Verified-result finalization failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
