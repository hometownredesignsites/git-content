#!/usr/bin/env python3
"""Stage a complete generation result as one immutable batch on content-post/main."""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chatgpt_worker.git_store import GitJobStore, GitStoreError  # noqa: E402
from chatgpt_worker.queue import FINAL_FILES, QueueConflict  # noqa: E402


CANDIDATE_KEYS = {1: "forty", 2: "landed", 3: "story"}
SLUG_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
BATCH_RE = re.compile(r"[0-9]+-[0-9]+")
PRIVATE_REMOTE = "https://github.com/hometownredesignsites/git-content-private.git"
CONTENT_POST_REMOTE = "https://github.com/hometownredesignsites/content-post.git"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def batch_id_for(job: dict) -> str:
    created = datetime.fromisoformat(str(job["created_at_utc"]).replace("Z", "+00:00"))
    if created.tzinfo is None:
        raise ValueError("Generation job timestamp must include a timezone.")
    millis = int(created.timestamp() * 1000)
    suffix = int(job["job_id"].replace("-", ""), 16)
    return f"{millis}-{suffix}"


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    environment = dict(os.environ)
    environment["GIT_TERMINAL_PROMPT"] = "0"
    try:
        result = subprocess.run(["git", *args], cwd=repo, text=True, encoding="utf-8",
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
                                timeout=120, env=environment)
    except subprocess.TimeoutExpired as error:
        raise GitStoreError("A content-post Git operation exceeded its time limit.") from error
    if check and result.returncode:
        raise GitStoreError("A content-post Git operation failed; command output is withheld.")
    return result


def configure_github_credentials() -> None:
    """Pass repo-scoped Actions tokens to nested Git commands without storing them."""
    tokens = (
        (PRIVATE_REMOTE, os.environ.get("PRIVATE_RESULTS_TOKEN", "")),
        (CONTENT_POST_REMOTE, os.environ.get("CONTENT_POST_DISPATCH_TOKEN", "")),
    )
    if not any(token for _remote, token in tokens):
        return
    if any(not token for _remote, token in tokens):
        raise GitStoreError("Required private repository credentials are unavailable.")
    try:
        count = int(os.environ.get("GIT_CONFIG_COUNT", "0"))
    except ValueError as error:
        raise GitStoreError("Git credential configuration is invalid.") from error
    for offset, (remote, token) in enumerate(tokens):
        index = count + offset
        authorization = base64.b64encode(f"x-access-token:{token}".encode("utf-8")).decode("ascii")
        os.environ[f"GIT_CONFIG_KEY_{index}"] = f"http.{remote}.extraheader"
        os.environ[f"GIT_CONFIG_VALUE_{index}"] = f"AUTHORIZATION: basic {authorization}"
    os.environ["GIT_CONFIG_COUNT"] = str(count + len(tokens))
    os.environ["GIT_TERMINAL_PROMPT"] = "0"


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def git_bytes(repo: Path, *args: str) -> bytes:
    try:
        result = subprocess.run(["git", *args], cwd=repo, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, check=False, timeout=120)
    except subprocess.TimeoutExpired as error:
        raise GitStoreError("A content-post readback exceeded its time limit.") from error
    if result.returncode:
        raise GitStoreError("A content-post readback failed; command output is withheld.")
    return result.stdout


def stage_exact_html(repo: Path, path: Path) -> None:
    relative = path.relative_to(repo).as_posix()
    try:
        blob = subprocess.run(
            ["git", "hash-object", "-w", "--no-filters", "--stdin"], cwd=repo,
            input=path.read_bytes(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=False, timeout=120,
        )
    except subprocess.TimeoutExpired as error:
        raise GitStoreError("Exact HTML staging exceeded its time limit.") from error
    if blob.returncode:
        raise GitStoreError("Could not stage exact HTML bytes for content-post.")
    blob_id = blob.stdout.decode("ascii").strip()
    git(repo, "update-index", "--add", "--cacheinfo", "100644", blob_id, relative)


def safe_repo_path(repo: Path, relative: Path) -> Path:
    root = repo.resolve()
    target = repo / relative
    cursor = repo
    for part in relative.parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise QueueConflict("Content-post handoff paths cannot use symbolic links.")
    if not target.resolve().is_relative_to(root):
        raise QueueConflict("Content-post handoff path escaped its repository.")
    return target


def content_post_slug(website: str) -> str:
    parsed = urlsplit(website if "://" in website else "https://" + website)
    host = (parsed.hostname or "").lower().removeprefix("www.")
    slug = host.split(".")[0]
    if parsed.scheme not in {"http", "https"} or not SLUG_RE.fullmatch(slug):
        raise QueueConflict("Private generation job has no valid content-post website slug.")
    return slug


def valid_html(data: bytes) -> bool:
    try:
        source = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return False
    return bool(re.search(r"(?is)(<!doctype\s+html|<html\b)", source)
                and re.search(r"(?is)</html>\s*$", source))


def checkout_main(repo: Path) -> None:
    git(repo, "fetch", "--quiet", "origin", "+refs/heads/main:refs/remotes/origin/main")
    git(repo, "switch", "--quiet", "--force-create", "main", "origin/main")


def verify_batch_snapshot(repo: Path, queue_rel: Path, assignment: dict,
                          html_by_number: dict[int, bytes]) -> None:
    git(repo, "fetch", "--quiet", "origin", "+refs/heads/main:refs/remotes/origin/main")
    ref = "refs/remotes/origin/main"
    base = queue_rel.as_posix()
    try:
        saved_assignment = json.loads(git_bytes(repo, "show", f"{ref}:{base}/assignment.json"))
    except json.JSONDecodeError as error:
        raise QueueConflict("Content-post main batch assignment readback is invalid.") from error
    if saved_assignment != assignment:
        raise QueueConflict("Content-post main batch assignment failed exact readback verification.")
    for number, expected in html_by_number.items():
        saved = git_bytes(repo, "show", f"{ref}:{base}/concept-{number}.html")
        if saved != expected:
            raise QueueConflict(f"Content-post main candidate {number} failed exact readback verification.")


def stage_batch(repo: Path, *, slug: str, company: str, website: str, batch_id: str,
                queued_at: str, job_id: str, artifact_commit: str,
                candidates: dict[str, dict], artifacts: dict[str, bytes], retries: int = 5) -> None:
    if not BATCH_RE.fullmatch(batch_id):
        raise QueueConflict("Content-post batch ID has an invalid format.")
    queue_rel = Path("sites") / slug / "queue" / batch_id
    html_by_number: dict[int, bytes] = {}
    candidate_records = {}
    for number, key in CANDIDATE_KEYS.items():
        html = artifacts.get(key)
        source = candidates.get(key, {})
        filename = FINAL_FILES[key]
        if source.get("filename") != filename or source.get("qa_status") != "PASS":
            raise QueueConflict(f"Completed result metadata is invalid for candidate {number}.")
        if not isinstance(html, bytes) or not valid_html(html):
            raise QueueConflict(f"Completed result is missing valid HTML for candidate {number}.")
        digest = hashlib.sha256(html).hexdigest()
        if source.get("sha256") != digest or source.get("bytes") != len(html):
            raise QueueConflict(f"Completed result digest does not match candidate {number} bytes.")
        html_by_number[number] = html
        candidate_records[str(number)] = {
            "input_file": f"concept-{number}.html",
            "source_candidate": filename,
            "source_run": job_id,
            "source_commit": artifact_commit,
            "source_sha256": digest,
        }
    assignment = {
        "schema_version": 1,
        "task_id": f"{slug}--{batch_id}",
        "site_slug": slug,
        "company": company,
        "website": website,
        "batch_id": batch_id,
        "source_run": job_id,
        "source_commit": artifact_commit,
        "queued_at_utc": queued_at,
        "candidates": candidate_records,
    }

    for attempt in range(retries):
        checkout_main(repo)
        paths = {
            "assignment": safe_repo_path(repo, queue_rel / "assignment.json"),
            **{str(number): safe_repo_path(repo, queue_rel / f"concept-{number}.html")
               for number in (1, 2, 3)},
        }
        present = [path.exists() for path in paths.values()]
        if any(present):
            if not all(present):
                raise QueueConflict("Immutable content-post batch is incomplete; refusing to replace it.")
            if read_json(paths["assignment"]) != assignment or any(
                    paths[str(number)].read_bytes() != html_by_number[number] for number in (1, 2, 3)):
                raise QueueConflict("Immutable content-post batch conflicts with this generation result.")
            verify_batch_snapshot(repo, queue_rel, assignment, html_by_number)
            return

        paths["assignment"].parent.mkdir(parents=True, exist_ok=True)
        for number in (1, 2, 3):
            paths[str(number)].write_bytes(html_by_number[number])
            stage_exact_html(repo, paths[str(number)])
        paths["assignment"].write_text(json.dumps(assignment, indent=2, ensure_ascii=False) + "\n",
                                       encoding="utf-8")
        git(repo, "add", "--", (queue_rel / "assignment.json").as_posix())
        if git(repo, "diff", "--cached", "--quiet", check=False).returncode == 0:
            verify_batch_snapshot(repo, queue_rel, assignment, html_by_number)
            return
        git(repo, "-c", "user.name=ChatGPT Worker Publisher", "-c",
            "user.email=chatgpt-worker-publisher@users.noreply.github.com",
            "commit", "--quiet", "-m", f"content-post: stage {slug} batch {batch_id}")
        pushed = git(repo, "push", "origin", "HEAD:refs/heads/main", check=False)
        if pushed.returncode == 0:
            verify_batch_snapshot(repo, queue_rel, assignment, html_by_number)
            return
        if attempt + 1 == retries:
            break
        time.sleep(1)
    raise GitStoreError("Content-post main kept advancing; batch handoff remains pending.")


def stage_all(remote_url: str, job: dict, artifacts: dict[str, bytes], batch_id: str,
              queued_at: str) -> None:
    row = job.get("row", {})
    company = str(row.get("business", "")).strip()
    website = str(row.get("website", "")).strip()
    if not company or not website:
        raise QueueConflict("Private generation job is missing valid content-post identity fields.")
    slug = content_post_slug(website)
    artifact_commit = job["result"].get("artifact_commit", "")
    if not re.fullmatch(r"[0-9a-f]{40}", str(artifact_commit)):
        raise QueueConflict("Private result has no valid source artifact commit.")
    with tempfile.TemporaryDirectory(prefix="chatgpt-content-post-handoff-") as temp:
        checkout = Path(temp) / "repo"
        environment = dict(os.environ)
        environment["GIT_TERMINAL_PROMPT"] = "0"
        try:
            cloned = subprocess.run(["git", "clone", "-c", "core.autocrlf=false", "--quiet", "--no-checkout", remote_url, str(checkout)],
                                    text=True, encoding="utf-8", stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, check=False, timeout=120, env=environment)
        except subprocess.TimeoutExpired as error:
            raise GitStoreError("Content-post clone exceeded its time limit.") from error
        if cloned.returncode:
            raise GitStoreError("Could not open the private content-post repository.")
        stage_batch(checkout, slug=slug, company=company, website=website, batch_id=batch_id,
                    queued_at=queued_at, job_id=str(job["job_id"]), artifact_commit=artifact_commit,
                    candidates=job["result"]["candidates"], artifacts=artifacts)


def handoff_one(store: GitJobStore, job_id: str, content_post_remote: str) -> dict:
    job, artifacts = store.read_completed_artifacts(job_id)
    batch_id = job.get("handoff", {}).get("content_post_batch_id") or batch_id_for(job)
    reserved = store.reserve_content_post_handoff(job_id, batch_id, utc_now())
    queued_at = reserved.get("handoff", {}).get("reserved_at_utc")
    if not queued_at:
        raise QueueConflict("Reserved handoff has no stable queue timestamp.")
    stage_all(content_post_remote, job, artifacts, batch_id, queued_at)
    finished = store.mark_content_post_handed_off(job_id, batch_id, utc_now())
    return {
        "status": finished.get("handoff", {}).get("status"),
        "job_id": job_id,
        "content_post_batch_id": batch_id,
        "candidates_staged": 3,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-remote", default=os.environ.get("GIT_CONTENT_PRIVATE_REMOTE", PRIVATE_REMOTE))
    parser.add_argument("--private-branch", default="chatgpt-worker")
    parser.add_argument("--content-post-remote", default=os.environ.get("CONTENT_POST_REMOTE", CONTENT_POST_REMOTE))
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--job-id")
    target.add_argument("--all-pending", action="store_true",
                        help="handoff every completed PASS job with a pending content-post handoff")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        configure_github_credentials()
        store = GitJobStore(args.private_remote, args.private_branch)
        if args.all_pending:
            pending = [job for job in store.list_jobs()
                       if job.get("status") == "completed"
                       and isinstance(job.get("result"), dict)
                       and job["result"].get("qa_status") == "PASS"
                       and job.get("handoff", {}).get("status") == "pending"]
            outcomes = [handoff_one(store, str(job["job_id"]), args.content_post_remote)
                        for job in pending]
            print(json.dumps({"status": "complete", "processed": len(outcomes),
                              "jobs": outcomes}, sort_keys=True))
        else:
            print(json.dumps(handoff_one(store, args.job_id, args.content_post_remote), sort_keys=True))
        return 0
    except (GitStoreError, QueueConflict, ValueError, TypeError, KeyError, OSError) as error:
        print(f"Content-post handoff failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
