from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from uuid import uuid4

from chatgpt_worker.queue import QueueConflict, complete
from chatgpt_worker.scripts.purge_temp_evidence import PurgeError, purge
from chatgpt_worker.scripts.discover_temp_evidence import discover
from chatgpt_worker.scripts.verify_temp_evidence import verify


class TempEvidenceRetentionTests(unittest.TestCase):
    def test_verified_completion_may_use_expired_but_current_lock(self):
        now = datetime(2026, 12, 7, tzinfo=timezone.utc)
        job_id, lock_id = str(uuid4()), str(uuid4())
        lock = {"job_id": job_id, "lock_id": lock_id,
                "expires_at_utc": "2026-12-06T23:00:00Z"}
        result = {
            "lock_id": lock_id,
            "qa_status": "PASS",
            "candidates": {
                slot: {"filename": filename, "qa_status": "PASS", "bytes": 1,
                       "sha256": hashlib.sha256(slot.encode()).hexdigest()}
                for slot, filename in {
                    "forty": "candidate-forty.html",
                    "landed": "candidate-landed.html",
                    "story": "candidate-story.html",
                }.items()
            },
        }
        job = {"job_id": job_id, "status": "assigned", "handoff": {"status": "not_ready"}}
        with self.assertRaises(QueueConflict):
            complete(job, lock, now, result)
        completed = complete(job, lock, now, result, allow_expired_lock=True)
        self.assertEqual(completed["status"], "completed")
        self.assertEqual(completed["handoff"]["status"], "pending")

    def test_verify_requires_current_lock_and_exact_evidence_digests(self):
        with tempfile.TemporaryDirectory(prefix="temp-evidence-verify-") as temp:
            root = Path(temp)
            job_id, lock_id = str(uuid4()), str(uuid4())
            now = datetime(2026, 11, 28, tzinfo=timezone.utc)
            inbox = root / "private_automation/queue/generation/current-todo"
            inbox.mkdir(parents=True)
            (inbox / "assignment.json").write_text(json.dumps({"status": "assigned", "job_id": job_id}), encoding="utf-8")
            (inbox / "in-progress.json").write_text(json.dumps({
                "job_id": job_id, "lock_id": lock_id, "expires_at_utc": "2026-11-27T23:00:00Z",
            }), encoding="utf-8")
            jobs = root / "private_automation/queue/generation/jobs"
            jobs.mkdir(parents=True)
            (jobs / f"{job_id}.json").write_text(json.dumps({"job_id": job_id, "status": "assigned"}), encoding="utf-8")
            evidence = root / "evidence" / job_id / f"lock-{lock_id}"
            evidence.mkdir(parents=True)
            qa = json.dumps({"job_id": job_id, "lock_id": lock_id,
                             "native_qa_status": "PASS"}).encode()
            (evidence / "native-qa.json").write_bytes(qa)
            manifest = {
                "schema_version": 1, "job_id": job_id, "lock_id": lock_id,
                "created_at_utc": "2026-11-27T00:00:00Z", "expires_at_utc": "2026-12-04T00:00:00Z",
                "files": [{"path": f"evidence/{job_id}/lock-{lock_id}/native-qa.json",
                           "bytes": len(qa), "sha256": hashlib.sha256(qa).hexdigest()}],
            }
            (evidence / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            # Expiry is a worker-overlap boundary. The verifier can still
            # finalize while this exact lock remains current.
            verify(root, root, job_id, lock_id, now)
            matrix = discover(root, root, "private-head", "temp-head")
            self.assertEqual(matrix["include"][0]["lock_id"], lock_id)
            with self.assertRaises(PurgeError):
                verify(root, root, job_id, str(uuid4()), now)
            (inbox / "in-progress.json").write_text(json.dumps({
                "job_id": job_id, "lock_id": str(uuid4()), "expires_at_utc": "2026-11-28T01:00:00Z",
            }), encoding="utf-8")
            # A replacement lock fences evidence published under the old lock.
            with self.assertRaises(PurgeError):
                verify(root, root, job_id, lock_id, now)
            self.assertEqual(discover(root, root, "private-head", "temp-head"), {"include": []})
            (inbox / "in-progress.json").write_text(json.dumps({
                "job_id": job_id, "lock_id": lock_id, "expires_at_utc": "2026-11-27T23:00:00Z",
            }), encoding="utf-8")
            (evidence / "native-qa.json").write_bytes(b"altered")
            with self.assertRaises(PurgeError):
                verify(root, root, job_id, lock_id, now)

    def test_prune_rewrites_only_temp_branch_and_keeps_unexpired_entry(self):
        with tempfile.TemporaryDirectory(prefix="temp-evidence-retention-") as temp:
            root = Path(temp)
            remote, seed = root / "private.git", root / "seed"
            subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
            subprocess.run(["git", "init", "-b", "temp", str(seed)], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(seed), "config", "user.name", "Retention Test"], check=True)
            subprocess.run(["git", "-C", str(seed), "config", "user.email", "retention@example.invalid"], check=True)
            now = datetime(2026, 11, 28, tzinfo=timezone.utc)
            entries = [(str(uuid4()), str(uuid4()), now.replace(day=19)),
                       (str(uuid4()), str(uuid4()), now.replace(day=27))]
            for job, lock_id, created in entries:
                base = seed / "evidence" / job / f"lock-{lock_id}"
                base.mkdir(parents=True)
                payload = f"private-evidence-{lock_id}".encode()
                (base / "native-qa.json").write_bytes(payload)
                manifest = {
                    "schema_version": 1, "job_id": job, "lock_id": lock_id,
                    "created_at_utc": created.isoformat().replace("+00:00", "Z"),
                    "expires_at_utc": (created + timedelta(days=7)).isoformat().replace("+00:00", "Z"),
                    "files": [{"path": f"evidence/{job}/lock-{lock_id}/native-qa.json",
                               "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}],
                }
                (base / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            subprocess.run(["git", "-C", str(seed), "add", "."], check=True)
            subprocess.run(["git", "-C", str(seed), "commit", "-m", "seed temp"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(seed), "remote", "add", "origin", str(remote)], check=True)
            subprocess.run(["git", "-C", str(seed), "push", "origin", "temp"], check=True, capture_output=True)
            checkout = root / "checkout"
            subprocess.run(["git", "clone", "--quiet", "--branch", "temp", str(remote), str(checkout)], check=True, capture_output=True)
            removed = purge(checkout, now)
            self.assertEqual(removed, 1)
            head = subprocess.check_output(["git", "--git-dir", str(remote), "rev-parse", "refs/heads/temp"], text=True).strip()
            tree = subprocess.check_output(["git", "--git-dir", str(remote), "ls-tree", "-r", "--name-only", head], text=True)
            kept_job, kept_lock, _ = entries[1]
            removed_job, _, _ = entries[0]
            self.assertIn(f"evidence/{kept_job}/lock-{kept_lock}/manifest.json", tree)
            self.assertNotIn(removed_job, tree)
            count = subprocess.check_output(["git", "--git-dir", str(remote), "rev-list", "--count", "refs/heads/temp"], text=True).strip()
            self.assertEqual(count, "1")


if __name__ == "__main__":
    unittest.main()
