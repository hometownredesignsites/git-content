from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from chatgpt_worker.scripts.purge_temp_evidence import purge
from chatgpt_worker.scripts.verify_temp_evidence import verify
from chatgpt_worker.scripts.purge_temp_evidence import PurgeError


class TempEvidenceRetentionTests(unittest.TestCase):
    def test_verify_requires_current_epoch_and_exact_evidence_digests(self):
        with tempfile.TemporaryDirectory(prefix="temp-evidence-verify-") as temp:
            root = Path(temp)
            job_id = "11111111-1111-4111-8111-111111111111"
            epoch = 3
            worker = "worker-test"
            now = datetime(2026, 11, 28, tzinfo=timezone.utc)
            job_path = root / "private_automation/queue/generation/jobs" / f"{job_id}.json"
            job_path.parent.mkdir(parents=True)
            job_path.write_text(json.dumps({
                "job_id": job_id, "claim_epoch": epoch, "status": "generating",
                "claim": {"worker_id": worker, "lease_expires_at_utc": "2026-11-28T01:00:00Z"},
            }), encoding="utf-8")
            evidence = root / "evidence" / job_id / f"epoch-{epoch}"
            evidence.mkdir(parents=True)
            qa = json.dumps({"job_id": job_id, "claim_epoch": epoch,
                             "native_qa_status": "PASS"}).encode()
            (evidence / "native-qa.json").write_bytes(qa)
            manifest = {
                "schema_version": 1, "job_id": job_id, "claim_epoch": epoch,
                "created_at_utc": "2026-11-27T00:00:00Z", "expires_at_utc": "2026-12-04T00:00:00Z",
                "files": [{"path": f"evidence/{job_id}/epoch-{epoch}/native-qa.json",
                           "bytes": len(qa), "sha256": hashlib.sha256(qa).hexdigest()}],
            }
            (evidence / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            verify(root, root, job_id, epoch, worker, now)
            with self.assertRaises(PurgeError):
                verify(root, root, job_id, epoch - 1, worker, now)
            (evidence / "native-qa.json").write_bytes(b"altered")
            with self.assertRaises(PurgeError):
                verify(root, root, job_id, epoch, worker, now)

    def test_prune_rewrites_only_temp_branch_and_keeps_unexpired_entry(self):
        with tempfile.TemporaryDirectory(prefix="temp-evidence-retention-") as temp:
            root = Path(temp)
            remote = root / "private.git"
            seed = root / "seed"
            subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
            subprocess.run(["git", "init", "-b", "temp", str(seed)], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(seed), "config", "user.name", "Retention Test"], check=True)
            subprocess.run(["git", "-C", str(seed), "config", "user.email", "retention@example.invalid"], check=True)
            now = datetime(2026, 11, 28, tzinfo=timezone.utc)
            entries = [
                ("11111111-1111-4111-8111-111111111111", 1, now.replace(day=19)),
                ("22222222-2222-4222-8222-222222222222", 2, now.replace(day=27)),
            ]
            for job, epoch, created in entries:
                base = seed / "evidence" / job / f"epoch-{epoch}"
                base.mkdir(parents=True)
                payload = f"private-evidence-{epoch}".encode()
                (base / "native-qa.json").write_bytes(payload)
                manifest = {
                    "schema_version": 1,
                    "job_id": job,
                    "claim_epoch": epoch,
                    "created_at_utc": created.isoformat().replace("+00:00", "Z"),
                    "expires_at_utc": (created + timedelta(days=7)).isoformat().replace("+00:00", "Z"),
                    "files": [{"path": f"evidence/{job}/epoch-{epoch}/native-qa.json",
                               "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}],
                }
                (base / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            subprocess.run(["git", "-C", str(seed), "add", "."], check=True)
            subprocess.run(["git", "-C", str(seed), "commit", "-m", "seed temp"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(seed), "remote", "add", "origin", str(remote)], check=True)
            subprocess.run(["git", "-C", str(seed), "push", "origin", "temp"], check=True, capture_output=True)
            checkout = root / "checkout"
            subprocess.run(["git", "clone", "--quiet", "--branch", "temp", str(remote), str(checkout)],
                           check=True, capture_output=True)
            removed = purge(checkout, now)
            self.assertEqual(removed, 1)
            head = subprocess.check_output(["git", "--git-dir", str(remote), "rev-parse", "refs/heads/temp"], text=True).strip()
            tree = subprocess.check_output(["git", "--git-dir", str(remote), "ls-tree", "-r", "--name-only", head], text=True)
            self.assertIn("evidence/22222222-2222-4222-8222-222222222222/epoch-2/manifest.json", tree)
            self.assertNotIn("11111111-1111-4111-8111-111111111111", tree)
            count = subprocess.check_output(["git", "--git-dir", str(remote), "rev-list", "--count", "refs/heads/temp"], text=True).strip()
            self.assertEqual(count, "1")

    def test_weekly_snapshot_rewrites_history_even_when_fixture_was_already_deleted(self):
        with tempfile.TemporaryDirectory(prefix="temp-evidence-history-only-") as temp:
            root = Path(temp)
            remote = root / "private.git"
            seed = root / "seed"
            subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
            subprocess.run(["git", "init", "-b", "temp", str(seed)], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(seed), "config", "user.name", "Retention Test"], check=True)
            subprocess.run(["git", "-C", str(seed), "config", "user.email", "retention@example.invalid"], check=True)
            fixture = seed / "evidence" / "33333333-3333-4333-8333-333333333333" / "epoch-1" / "synthetic-fixture.json"
            fixture.parent.mkdir(parents=True)
            fixture.write_text('{"synthetic":true}\n', encoding="utf-8")
            subprocess.run(["git", "-C", str(seed), "add", "."], check=True)
            subprocess.run(["git", "-C", str(seed), "commit", "-m", "add synthetic fixture"], check=True, capture_output=True)
            original_blob = subprocess.check_output(["git", "-C", str(seed), "rev-parse", "HEAD:evidence/33333333-3333-4333-8333-333333333333/epoch-1/synthetic-fixture.json"], text=True).strip()
            fixture.unlink()
            subprocess.run(["git", "-C", str(seed), "add", "-u"], check=True)
            subprocess.run(["git", "-C", str(seed), "commit", "-m", "remove synthetic fixture"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(seed), "remote", "add", "origin", str(remote)], check=True)
            subprocess.run(["git", "-C", str(seed), "push", "origin", "temp"], check=True, capture_output=True)
            checkout = root / "checkout"
            subprocess.run(["git", "clone", "--quiet", "--branch", "temp", str(remote), str(checkout)], check=True, capture_output=True)

            removed = purge(checkout, datetime(2026, 11, 29, tzinfo=timezone.utc))

            self.assertEqual(removed, 0)
            head = subprocess.check_output(["git", "--git-dir", str(remote), "rev-parse", "refs/heads/temp"], text=True).strip()
            count = subprocess.check_output(["git", "--git-dir", str(remote), "rev-list", "--count", head], text=True).strip()
            tree = subprocess.check_output(["git", "--git-dir", str(remote), "ls-tree", "-r", "--name-only", head], text=True)
            self.assertEqual(count, "1")
            self.assertEqual(tree, "")
            self.assertEqual(subprocess.check_output(["git", "--git-dir", str(remote), "rev-parse", f"{head}^{{tree}}"], text=True).strip(), "4b825dc642cb6eb9a060e54bf8d69288fbee4904")
            self.assertEqual(subprocess.check_output(["git", "--git-dir", str(remote), "cat-file", "-t", original_blob], text=True).strip(), "blob")


if __name__ == "__main__":
    unittest.main()
