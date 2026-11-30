#!/usr/bin/env python3
"""Exercise claim fencing and non-fast-forward rejection using only private temp."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chatgpt_worker.queue import (  # noqa: E402
    QueueConflict,
    claim,
    complete,
    expire_claim,
    heartbeat,
    reconcile_sources,
    timestamp,
)
from chatgpt_worker.scripts.verify_synthetic_temp_evidence import verify_synthetic  # noqa: E402


class LifecycleTestError(RuntimeError):
    pass


def git(repo: Path, *args: str, operation: str,
        input_bytes: bytes | None = None,
        check: bool = True) -> subprocess.CompletedProcess[bytes]:
    result = subprocess.run(["git", *args], cwd=repo, input=input_bytes,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            check=False, timeout=120)
    if check and result.returncode:
        raise LifecycleTestError(
            f"Git operation '{operation}' failed (exit {result.returncode}); output is withheld."
        )
    return result


def result_record() -> dict:
    candidates = {}
    for slot, filename in (("forty", "candidate-forty.html"),
                           ("landed", "candidate-landed.html"),
                           ("story", "candidate-story.html")):
        content = f"synthetic lifecycle {slot}".encode("utf-8")
        candidates[slot] = {
            "filename": filename,
            "bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
            "qa_status": "PASS",
        }
    return {"run_path": "results/synthetic-lifecycle/run", "qa_status": "PASS",
            "candidates": candidates}


def exercise_transitions(now: datetime) -> tuple[str, int, str, dict]:
    source_id = str(uuid4())
    source = {
        "job_id": source_id,
        "batch_id": str(uuid4()),
        "provider": "chatgpt-worker",
        "result_slug": "synthetic-lifecycle",
        "row": {"website": "https://example.invalid", "business": "Synthetic fixture"},
    }
    jobs, _ = reconcile_sources([source], {}, now)
    job_id, queued = next(iter(jobs.items()))

    winner = claim(queued, "synthetic-writer-a", now)
    competing = claim(queued, "synthetic-writer-b", now)
    if winner["claim_epoch"] != competing["claim_epoch"]:
        raise LifecycleTestError("Competing claim proposals did not start from the same epoch.")

    renewed = heartbeat(winner, "synthetic-writer-a", now + timedelta(minutes=15), 1)
    if renewed["claim"]["lease_expires_at_utc"] != timestamp(now + timedelta(minutes=75)):
        raise LifecycleTestError("Heartbeat did not extend the lease by the configured interval.")

    for stale_worker, stale_epoch in (("synthetic-writer-b", 1), ("synthetic-writer-a", 2)):
        try:
            heartbeat(renewed, stale_worker, now + timedelta(minutes=20), stale_epoch)
        except QueueConflict:
            continue
        raise LifecycleTestError("A stale heartbeat was accepted.")

    recovered = expire_claim(renewed, now + timedelta(minutes=76))
    if recovered["status"] != "queued" or recovered["claim"] is not None:
        raise LifecycleTestError("Expired claim was not safely returned to the queue.")
    retried = claim(recovered, "synthetic-writer-b", now + timedelta(minutes=77))
    if retried["claim_epoch"] != 2:
        raise LifecycleTestError("Retry did not increment the claim epoch.")
    try:
        heartbeat(retried, "synthetic-writer-a", now + timedelta(minutes=78), 1)
    except QueueConflict:
        pass
    else:
        raise LifecycleTestError("A previous-epoch heartbeat was accepted after retry.")

    try:
        complete(retried, "synthetic-writer-a", now + timedelta(minutes=78), 1, result_record())
    except QueueConflict:
        pass
    else:
        raise LifecycleTestError("A stale completion was accepted.")

    completed = complete(retried, "synthetic-writer-b", now + timedelta(minutes=78), 2, result_record())
    if completed["status"] != "completed" or completed["claim"] is not None:
        raise LifecycleTestError("Current-epoch completion failed.")

    checks = {
        "competing_claims_share_observed_epoch": True,
        "heartbeat_renewal": True,
        "stale_worker_heartbeat_rejected": True,
        "stale_epoch_heartbeat_rejected": True,
        "expiry_requeues_and_preserves_history": recovered["attempts"][0]["status"] == "lease_expired",
        "retry_increments_epoch": retried["claim_epoch"] == 2,
        "previous_epoch_heartbeat_rejected_after_retry": True,
        "stale_completion_rejected": True,
        "current_epoch_completion_accepted": True,
    }
    if not all(checks.values()):
        raise LifecycleTestError("A synthetic claim lifecycle check failed.")
    return job_id, 2, "synthetic-writer-b", {
        "synthetic": True,
        "job_id": job_id,
        "claim_epoch": 2,
        "worker_id": "synthetic-writer-b",
        "status": completed["status"],
        "checks": checks,
    }


def write_package(root: Path, job_id: str, epoch: int, worker_id: str,
                  lifecycle: dict, lease_expires: str, created: datetime) -> str:
    base = root / "evidence" / job_id / f"epoch-{epoch}"
    if base.exists() or base.is_symlink():
        raise LifecycleTestError("Generated synthetic evidence path already exists.")
    base.mkdir(parents=True)
    files = {
        "claim-lifecycle.json": json.dumps(lifecycle, indent=2, sort_keys=True).encode("utf-8") + b"\n",
        "synthetic-claim.json": json.dumps({
            "synthetic": True,
            "job_id": job_id,
            "claim_epoch": epoch,
            "worker_id": worker_id,
            "lease_expires_at_utc": lease_expires,
        }, indent=2, sort_keys=True).encode("utf-8") + b"\n",
        "native-qa.json": json.dumps({
            "synthetic": True,
            "job_id": job_id,
            "claim_epoch": epoch,
            "native_qa_status": "PASS",
        }, indent=2, sort_keys=True).encode("utf-8") + b"\n",
    }
    manifest_files = []
    for name, content in files.items():
        target = base / name
        target.write_bytes(content)
        relative = PurePosixPath("evidence") / job_id / f"epoch-{epoch}" / name
        manifest_files.append({"path": relative.as_posix(), "bytes": len(content),
                               "sha256": hashlib.sha256(content).hexdigest()})
    manifest = {
        "schema_version": 1,
        "job_id": job_id,
        "claim_epoch": epoch,
        "created_at_utc": timestamp(created),
        "expires_at_utc": timestamp(created + timedelta(days=7)),
        "files": manifest_files,
    }
    manifest_bytes = json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8") + b"\n"
    (base / "manifest.json").write_bytes(manifest_bytes)
    verify_synthetic(root, job_id, epoch)
    return hashlib.sha256(manifest_bytes).hexdigest()


def push_package_and_test_stale_ref(repo: Path, job_id: str,
                                    epoch: int, manifest_sha: str) -> None:
    branch = git(repo, "branch", "--show-current", operation="read_checkout_branch").stdout.decode().strip()
    if branch != "temp":
        raise LifecycleTestError("Synthetic lifecycle test must use the existing temp branch.")
    git(repo, "fetch", "--quiet", "origin", "+refs/heads/temp:refs/remotes/origin/temp",
        operation="fetch_temp_before_test")
    base_head = git(repo, "rev-parse", "refs/remotes/origin/temp",
                    operation="read_temp_base_head").stdout.decode().strip()
    git(repo, "reset", "--hard", base_head, operation="reset_to_temp_base")
    git(repo, "add", "--", f"evidence/{job_id}/epoch-{epoch}",
        operation="stage_synthetic_evidence")
    git(repo, "-c", "user.name=ChatGPT Worker Lifecycle Test", "-c",
        "user.email=chatgpt-worker-lifecycle@users.noreply.github.com",
        "commit", "--quiet", "-m", f"test: synthetic claim lifecycle {job_id} epoch {epoch}",
        operation="commit_synthetic_evidence")
    winner = git(repo, "rev-parse", "HEAD", operation="read_evidence_commit").stdout.decode().strip()
    pushed = git(repo, "push", "origin", "HEAD:refs/heads/temp",
                 operation="push_synthetic_evidence", check=False)
    if pushed.returncode:
        raise LifecycleTestError("Synthetic package push did not fast-forward the existing temp branch.")

    git(repo, "fetch", "--quiet", "origin", "+refs/heads/temp:refs/remotes/origin/temp",
        operation="refresh_temp_after_push")
    remote_head = git(repo, "rev-parse", "refs/remotes/origin/temp",
                      operation="read_temp_after_push").stdout.decode().strip()
    if remote_head != winner:
        raise LifecycleTestError("Temp branch changed unexpectedly after the synthetic package push.")
    remote_manifest = git(
        repo, "show", f"refs/remotes/origin/temp:evidence/{job_id}/epoch-{epoch}/manifest.json",
        operation="read_back_remote_manifest",
    ).stdout
    if hashlib.sha256(remote_manifest).hexdigest() != manifest_sha:
        raise LifecycleTestError("Remote manifest readback digest did not match.")
    manifest = json.loads(remote_manifest)
    for entry in manifest["files"]:
        remote_content = git(
            repo, "show", f"refs/remotes/origin/temp:{entry['path']}",
            operation="read_back_remote_evidence_file",
        ).stdout
        if (len(remote_content) != entry["bytes"]
                or hashlib.sha256(remote_content).hexdigest() != entry["sha256"]):
            raise LifecycleTestError("Remote synthetic lifecycle file failed exact-byte readback.")

    # Build a sibling commit from the observed old head and prove it cannot
    # replace the accepted winner through a normal non-force push.
    stale_blob = git(repo, "hash-object", "-w", "--stdin",
                     input_bytes=b"stale synthetic writer\n",
                     operation="write_stale_sibling_blob").stdout.decode().strip()
    stale_path = f"evidence/{job_id}/epoch-{epoch}/stale-writer.json"
    git(repo, "read-tree", base_head, operation="read_stale_sibling_base_tree")
    git(repo, "update-index", "--add", "--cacheinfo", f"100644,{stale_blob},{stale_path}",
        operation="add_stale_sibling_file")
    stale_tree = git(repo, "write-tree", operation="write_stale_sibling_tree").stdout.decode().strip()
    stale_commit = git(repo, "-c", "user.name=ChatGPT Worker Lifecycle Test", "-c",
                       "user.email=chatgpt-worker-lifecycle@users.noreply.github.com",
                       "commit-tree", stale_tree, "-p", base_head,
                       "-m", f"stale synthetic claim writer {job_id}",
                       operation="create_stale_sibling_commit").stdout.decode().strip()
    stale_push = git(repo, "push", "origin", f"{stale_commit}:refs/heads/temp",
                     operation="push_stale_sibling", check=False)
    if stale_push.returncode == 0:
        raise LifecycleTestError("GitHub accepted a stale sibling update to temp.")
    rejection_output = (stale_push.stdout + stale_push.stderr).decode("utf-8", "replace").lower()
    rejection_markers = ("non-fast-forward", "fetch first", "[rejected]", "updates were rejected")
    if not any(marker in rejection_output for marker in rejection_markers):
        raise LifecycleTestError(
            f"Stale sibling push failed without a verifiable non-fast-forward rejection "
            f"(exit {stale_push.returncode}); output is withheld."
        )
    remote_listing = git(repo, "ls-remote", "origin", "refs/heads/temp",
                         operation="verify_temp_after_stale_push").stdout.decode().splitlines()
    if len(remote_listing) != 1 or not remote_listing[0].split():
        raise LifecycleTestError("Could not verify the temp ref after the stale sibling push.")
    remote_after_stale = remote_listing[0].split()[0]
    if remote_after_stale != winner:
        raise LifecycleTestError("The temp ref changed after rejecting the stale sibling update.")

    print(json.dumps({
        "status": "PASS",
        "job_id": job_id,
        "claim_epoch": epoch,
        "temp_branch": "temp",
        "winning_commit": winner,
        "stale_sibling_commit": stale_commit,
        "stale_update_rejected": True,
        "manifest_sha256": manifest_sha,
    }, sort_keys=True))


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: test_synthetic_claim_lifecycle.py PRIVATE_TEMP_CHECKOUT", file=sys.stderr)
        return 2
    try:
        repo = Path(sys.argv[1]).resolve()
        now = datetime.now(timezone.utc).replace(microsecond=0)
        job_id, epoch, worker_id, lifecycle = exercise_transitions(now)
        claim_lease = timestamp(now + timedelta(minutes=137))
        manifest_sha = write_package(repo, job_id, epoch, worker_id, lifecycle,
                                     claim_lease, now)
        push_package_and_test_stale_ref(repo, job_id, epoch, manifest_sha)
        return 0
    except (LifecycleTestError, QueueConflict, OSError, ValueError, KeyError, TypeError) as error:
        print(f"Synthetic claim lifecycle test failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
