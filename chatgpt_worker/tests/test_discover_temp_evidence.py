from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from uuid import uuid4

from chatgpt_worker.scripts.discover_temp_evidence import discover
from chatgpt_worker.scripts.verify_temp_evidence import verify
from chatgpt_worker.scripts.purge_temp_evidence import PurgeError


class DiscoverTempEvidenceTests(unittest.TestCase):
    def test_discovery_includes_only_current_unexpired_claims_and_pins_manifest(self):
        with tempfile.TemporaryDirectory(prefix="temp-evidence-discover-") as temp:
            root = Path(temp)
            private = root / "private"
            evidence = root / "evidence"
            jobs = private / "private_automation/queue/generation/jobs"
            jobs.mkdir(parents=True)
            now = datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc)
            current_id, stale_id, expired_id = (str(uuid4()) for _ in range(3))

            def add_job(job_id: str, epoch: int, worker: str, lease: datetime) -> None:
                (jobs / f"{job_id}.json").write_text(json.dumps({
                    "job_id": job_id,
                    "claim_epoch": epoch,
                    "status": "generating",
                    "claim": {"worker_id": worker, "lease_expires_at_utc": lease.isoformat()},
                }), encoding="utf-8")
                manifest = evidence / "evidence" / job_id / f"epoch-{epoch}" / "manifest.json"
                manifest.parent.mkdir(parents=True)
                manifest.write_text("{}", encoding="utf-8")

            add_job(current_id, 4, "worker-current", now + timedelta(minutes=30))
            add_job(stale_id, 6, "worker-stale", now + timedelta(minutes=30))
            add_job(expired_id, 2, "worker-expired", now - timedelta(seconds=1))

            found = discover(private, evidence, "a" * 40, "b" * 40, now)
            self.assertEqual(len(found["include"]), 2)  # The expired lease is excluded.
            current = next(item for item in found["include"] if item["job_id"] == current_id)
            self.assertEqual(current["claim_epoch"], 4)
            self.assertEqual(current["worker_id"], "worker-current")
            self.assertEqual(current["manifest_sha256"], hashlib.sha256(b"{}").hexdigest())

            # A manifest is not scheduled when its path epoch no longer matches the live claim.
            stale_job = json.loads((jobs / f"{stale_id}.json").read_text(encoding="utf-8"))
            stale_job["claim_epoch"] = 7
            (jobs / f"{stale_id}.json").write_text(json.dumps(stale_job), encoding="utf-8")
            found = discover(private, evidence, "a" * 40, "b" * 40, now)
            self.assertEqual({item["job_id"] for item in found["include"]}, {current_id})

    def test_verifier_rejects_manifest_changed_after_discovery(self):
        with tempfile.TemporaryDirectory(prefix="temp-evidence-manifest-pin-") as temp:
            root = Path(temp)
            job_id = str(uuid4())
            now = datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc)
            job_path = root / "private_automation/queue/generation/jobs" / f"{job_id}.json"
            job_path.parent.mkdir(parents=True)
            job_path.write_text(json.dumps({
                "job_id": job_id,
                "claim_epoch": 1,
                "status": "generating",
                "claim": {"worker_id": "worker-test", "lease_expires_at_utc": (now + timedelta(minutes=10)).isoformat()},
            }), encoding="utf-8")
            manifest_path = root / "evidence" / job_id / "epoch-1" / "manifest.json"
            manifest_path.parent.mkdir(parents=True)
            manifest_path.write_text("{}", encoding="utf-8")
            expected = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
            manifest_path.write_text('{"changed":true}', encoding="utf-8")
            with self.assertRaises(PurgeError):
                verify(root, root, job_id, 1, "worker-test", now, expected)


if __name__ == "__main__":
    unittest.main()
