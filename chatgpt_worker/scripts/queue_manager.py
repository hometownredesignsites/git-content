#!/usr/bin/env python3
"""Reconcile and dispatch the single-lock private generation queue."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chatgpt_worker.git_store import GitJobStore, GitStoreError  # noqa: E402


def load_result(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError("Result JSON is missing or invalid.") from error
    if not isinstance(value, dict):
        raise ValueError("Result JSON must contain an object.")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--remote-url", default=os.environ.get(
        "GIT_CONTENT_PRIVATE_REMOTE", "https://github.com/hometownredesignsites/git-content-private.git"
    ))
    parser.add_argument("--branch", default="chatgpt-worker")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("reconcile-intake", help="Import opted-in private source jobs idempotently")
    sub.add_parser("recover-expired", help="Return an expired global lock's job to the queue")
    sub.add_parser("list", help="List queue state without customer fields")
    sub.add_parser("dispatch-next", help="Publish the next queued job to current-todo")
    lock = sub.add_parser("acquire-lock", help="Acquire the single current-todo lock")
    lock.add_argument("--job-id", required=True)
    lock.add_argument("--worker-id", required=True)
    lock.add_argument("--lock-id")
    lock.add_argument("--worker-display-name")
    lock.add_argument("--worker-email")
    complete = sub.add_parser("complete", help="Verify a PASS result and complete the locked job")
    complete.add_argument("--job-id", required=True)
    complete.add_argument("--lock-id", required=True)
    complete.add_argument("--result-json", required=True, type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    store = GitJobStore(args.remote_url, args.branch)
    try:
        if args.command == "reconcile-intake":
            result = store.reconcile_intake()
        elif args.command == "recover-expired":
            result = store.recover_expired(datetime.now(timezone.utc))
        elif args.command == "dispatch-next":
            result = store.dispatch_next(datetime.now(timezone.utc))
        elif args.command == "acquire-lock":
            result = store.acquire_lock(args.job_id, args.worker_id, datetime.now(timezone.utc), args.lock_id,
                                        args.worker_display_name, args.worker_email)
        elif args.command == "complete":
            result = store.complete_job(args.job_id, args.lock_id, load_result(args.result_json))
        elif args.command == "list":
            jobs = store.list_jobs()
            result = {"total": len(jobs), "states": {state: sum(job.get("status") == state for job in jobs)
                                                        for state in ("queued", "assigned", "completed", "blocked", "failed")}}
        else:
            raise ValueError("Unsupported queue command.")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (GitStoreError, ValueError, OSError) as error:
        print(f"Queue operation failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
