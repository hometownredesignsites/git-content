"""Pure queue records for the single in-progress-file worker protocol."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import re
from typing import Any
from uuid import UUID, uuid4, uuid5, NAMESPACE_URL


LOCK_TTL = timedelta(minutes=90)
JOB_NAMESPACE = "https://github.com/hometownredesignsites/git-content-private/chatgpt-worker/"
FINAL_FILES = {"forty": "candidate-forty.html", "landed": "candidate-landed.html", "story": "candidate-story.html"}


class QueueConflict(ValueError):
    """The requested queue transition conflicts with current state."""


def parse_time(value: str | datetime) -> datetime:
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Queue timestamps must include a timezone")
    return parsed.astimezone(timezone.utc)


def timestamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def stable_job_id(source_job_id: str) -> str:
    UUID(source_job_id)
    return str(uuid5(NAMESPACE_URL, JOB_NAMESPACE + source_job_id))


def reconcile_sources(source_jobs: list[dict[str, Any]], existing: dict[str, dict[str, Any]], now: datetime) -> tuple[dict[str, dict[str, Any]], dict[str, int]]:
    """Import only opted-in worker jobs; repeated intake scans are idempotent."""
    current = deepcopy(existing)
    created = ignored = 0
    for source in source_jobs:
        if source.get("provider") != "chatgpt-worker" or not isinstance(source.get("job_id"), str):
            ignored += 1
            continue
        job_id = stable_job_id(source["job_id"])
        if job_id in current:
            continue
        row, slug, batch_id = source.get("row"), source.get("result_slug"), source.get("batch_id")
        if (not isinstance(row, dict) or not row or any(not isinstance(v, str) for v in row.values())
                or not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)):
            ignored += 1
            continue
        try:
            UUID(batch_id)
        except (ValueError, TypeError):
            ignored += 1
            continue
        stamp = timestamp(now)
        current[job_id] = {
            "schema_version": 1, "job_id": job_id, "source_job_id": source["job_id"],
            "batch_id": batch_id, "provider": "chatgpt-worker", "result_slug": slug,
            "row": deepcopy(row), "status": "queued", "created_at_utc": stamp,
            "updated_at_utc": stamp, "result": None,
            "handoff": {"status": "not_ready", "content_post_batch_id": None, "handed_off_at_utc": None},
        }
        created += 1
    return current, {"created": created, "ignored": ignored, "total": len(current)}


def make_lock(job_id: str, customer_key: str, customer_name: str, worker_id: str, now: datetime,
              lock_id: str | None = None, worker_display_name: str | None = None,
              worker_email: str | None = None) -> dict[str, Any]:
    UUID(job_id)
    UUID(lock_id) if lock_id else None
    if not customer_key or not customer_name or not worker_id:
        raise ValueError("customer_key, customer_name, and worker_id are required")
    return {
        "schema_version": 1, "job_id": job_id, "customer_key": customer_key,
        "customer_name": customer_name,
        "worker_id": worker_id, "lock_id": lock_id or str(uuid4()),
        "worker_display_name": worker_display_name, "worker_email": worker_email,
        "started_at_utc": timestamp(now), "expires_at_utc": timestamp(now + LOCK_TTL),
    }


def complete(job: dict[str, Any], lock: dict[str, Any], now: datetime,
             result_record: dict[str, Any], *, allow_expired_lock: bool = False) -> dict[str, Any]:
    if job.get("job_id") != lock.get("job_id") or job.get("status") != "assigned":
        raise QueueConflict("Job is not the active assigned job")
    if result_record.get("lock_id") != lock.get("lock_id"):
        raise QueueConflict("Result does not match the current lock ID")
    if not allow_expired_lock and parse_time(lock.get("expires_at_utc")) <= now:
        raise QueueConflict("In-progress lock has expired")
    if not isinstance(result_record, dict) or result_record.get("qa_status") != "PASS":
        raise QueueConflict("Only a complete PASS result can finish a generation job")
    candidates = result_record.get("candidates")
    if not isinstance(candidates, dict) or set(candidates) != set(FINAL_FILES):
        raise QueueConflict("Result must contain exactly Forty, Landed, and Story")
    for slot, filename in FINAL_FILES.items():
        candidate = candidates[slot]
        if (not isinstance(candidate, dict) or candidate.get("filename") != filename
                or candidate.get("qa_status") != "PASS"):
            raise QueueConflict(f"Candidate {slot} is missing or did not pass")
        size, digest = candidate.get("bytes"), candidate.get("sha256")
        if (isinstance(size, bool) or not isinstance(size, int) or size <= 0
                or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest)):
            raise QueueConflict(f"Candidate {slot} has no verified byte count and SHA-256")
    updated = deepcopy(job)
    updated["result"] = deepcopy(result_record)
    updated["status"] = "completed"
    updated["updated_at_utc"] = timestamp(now)
    updated.setdefault("handoff", {})["status"] = "pending"
    return updated


def reserve_handoff(job: dict[str, Any], batch_id: str, now: datetime) -> dict[str, Any]:
    result_data = job.get("result")
    if job.get("status") != "completed" or not isinstance(result_data, dict) or result_data.get("qa_status") != "PASS":
        raise QueueConflict("Only a completed PASS job can enter content-post handoff")
    if not re.fullmatch(r"[0-9]+-[0-9]+", batch_id):
        raise ValueError("Content-post batch IDs must match the existing numeric-numeric format")
    result = deepcopy(job)
    handoff = result.setdefault("handoff", {})
    current_id = handoff.get("content_post_batch_id")
    if current_id:
        if current_id != batch_id or handoff.get("status") not in {"pending", "handed_off"}:
            raise QueueConflict("A different content-post batch ID is already reserved")
        return result
    if handoff.get("status") != "pending":
        raise QueueConflict("Only a pending handoff can reserve a content-post batch")
    handoff.update({"content_post_batch_id": batch_id, "reserved_at_utc": timestamp(now), "status": "pending"})
    result["updated_at_utc"] = timestamp(now)
    return result


def mark_handed_off(job: dict[str, Any], batch_id: str, now: datetime) -> dict[str, Any]:
    if job.get("status") != "completed" or job.get("handoff", {}).get("content_post_batch_id") != batch_id:
        raise QueueConflict("Completed job or reserved batch does not match handoff")
    if job["handoff"].get("status") == "handed_off":
        return deepcopy(job)
    if job["handoff"].get("status") != "pending":
        raise QueueConflict("Job handoff is not pending")
    result = deepcopy(job)
    result["handoff"].update({"status": "handed_off", "handed_off_at_utc": timestamp(now)})
    result["updated_at_utc"] = timestamp(now)
    return result
