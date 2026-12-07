#!/usr/bin/env python3
"""Stage one complete, generation-approved batch on content-post/main."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
from urllib.parse import urlsplit


CANDIDATE_NUMBERS = (1, 2, 3)
CANDIDATE_NAMES = {1: "forty", 2: "landed", 3: "story"}


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def git(directory: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(["git", *args], cwd=directory, check=False, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and result.returncode:
        raise RuntimeError("A content-post Git operation failed; details are withheld from public logs.")
    return result


def candidate_number(candidate: Path) -> int | None:
    reference = read_json(candidate / "debug" / "design_reference.json")
    try:
        number = int(reference.get("template_slot", 0))
    except (TypeError, ValueError):
        return None
    return number if number in CANDIDATE_NUMBERS else None


def passed_candidates(root: Path) -> dict[int, Path]:
    selected: dict[int, Path] = {}
    signatures: set[str] = set()
    for candidate in sorted(root.glob("run-*-site-1-candidate-*")):
        if not candidate.is_dir():
            continue
        if read_json(candidate / "run_notes.json").get("automated_success") is not True:
            continue
        number = candidate_number(candidate)
        if number is None or number in selected:
            continue
        browser = read_json(candidate / "debug" / "browser_qa.json")
        layout = browser.get("template_layout", {}) if isinstance(browser, dict) else {}
        signature = str(layout.get("signature_id", f"candidate-{number}"))
        if layout.get("pass") is False or signature in signatures:
            continue
        html = candidate / "files" / "inlined" / "index.html"
        if not html.is_file():
            continue
        text = html.read_text(encoding="utf-8-sig")
        if not re.search(r"(?is)(<!doctype\s+html|<html\b)", text) or not re.search(r"(?is)</html>\s*$", text):
            continue
        selected[number] = candidate
        signatures.add(signature)
    if set(selected) != set(CANDIDATE_NUMBERS):
        raise RuntimeError(f"Expected one passing inline HTML candidate for each of the three designs; found {sorted(selected)}")
    return selected


def site_slug(website: str) -> str:
    parsed = urlsplit(website if "://" in website else "https://" + website)
    host = (parsed.hostname or "").lower().removeprefix("www.")
    slug = host.split(".")[0]
    if parsed.scheme not in {"http", "https"} or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise ValueError("Job record does not contain a valid website host")
    return slug


def checkout_main(repo: Path) -> None:
    git(repo, "fetch", "origin", "+refs/heads/main:refs/remotes/origin/main")
    git(repo, "switch", "--force-create", "main", "origin/main")


def stage_batch(repo: Path, *, candidates: dict[int, Path], company: str, website: str,
                batch_id: str, source_run: str, source_commit: str,
                deliverables_dir: Path, run_record: dict) -> None:
    slug = site_slug(website)
    task_id = f"{slug}--{batch_id}"
    queue_rel = Path("sites") / slug / "queue" / batch_id
    target = repo / queue_rel
    queued_at = datetime.now(timezone.utc).isoformat()
    candidate_records = {}
    for number in CANDIDATE_NUMBERS:
        candidate = candidates[number]
        deliverable_name = f"candidate-{CANDIDATE_NAMES[number]}.html"
        deliverable = deliverables_dir / deliverable_name
        entry = run_record.get("deliverables", {}).get(deliverable.name, {})
        if (not deliverable.is_file() or not entry or entry.get("package_status") != "PASS"
                or entry.get("sha256") != hashlib.sha256(deliverable.read_bytes()).hexdigest()):
            raise RuntimeError(f"Standalone deliverable or digest is missing for candidate {number}.")
        target_name = f"concept-{number}.html"
        candidate_records[str(number)] = {
            "input_file": target_name,
            "source_candidate": candidate.name,
            "source_run": source_run,
            "source_commit": source_commit,
            "source_sha256": hashlib.sha256(deliverable.read_bytes()).hexdigest(),
        }

    assignment = {
        "schema_version": 1,
        "task_id": task_id,
        "site_slug": slug,
        "company": company,
        "website": website,
        "batch_id": batch_id,
        "source_run": source_run,
        "source_commit": source_commit,
        "queued_at_utc": queued_at,
        "candidates": candidate_records,
    }
    for attempt in range(5):
        checkout_main(repo)
        target.mkdir(parents=True, exist_ok=True)
        for number in CANDIDATE_NUMBERS:
            shutil.copyfile(deliverables_dir / candidate_records[str(number)]["input_file"], target / candidate_records[str(number)]["input_file"])
        (target / "assignment.json").write_text(
            json.dumps(assignment, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
        )
        git(repo, "add", "--", (queue_rel / "assignment.json").as_posix(),
            *((queue_rel / f"concept-{number}.html").as_posix() for number in CANDIDATE_NUMBERS))
        if git(repo, "diff", "--cached", "--quiet", check=False).returncode == 0:
            print("content-post/main: complete batch is already staged")
            return
        git(repo, "-c", "user.name=github-actions[bot]", "-c",
            "user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "commit", "-m", f"content-post: stage {slug} batch ({batch_id})")
        result = git(repo, "push", "origin", "HEAD:refs/heads/main", check=False)
        if result.returncode == 0:
            print("content-post/main: staged all three candidates as one batch")
            return
        if attempt == 4:
            raise RuntimeError("Could not stage the complete batch after repeated concurrent main updates")
        time.sleep(1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates-dir", type=Path, required=True)
    parser.add_argument("--deliverables-dir", type=Path, required=True)
    parser.add_argument("--job-file", type=Path, required=True)
    parser.add_argument("--content-post-dir", type=Path, required=True)
    args = parser.parse_args()
    job = read_json(args.job_file)
    row = job.get("row", {}) if isinstance(job.get("row"), dict) else {}
    company = str(row.get("business", "")).strip()
    website = str(row.get("website", "")).strip()
    if not company or not website or job.get("provider") != "chatgpt":
        raise RuntimeError("Private job record is missing its ChatGPT company and website context")
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    source_commit = os.environ.get("GITHUB_SHA", "")
    if not run_id.isdigit() or not attempt.isdigit() or not re.fullmatch(r"[0-9a-f]{40}", source_commit):
        raise RuntimeError("GitHub workflow run metadata is missing or invalid")
    batch_id = f"{run_id}-{attempt}"
    candidates = passed_candidates(args.candidates_dir.resolve())
    deliverables_dir = args.deliverables_dir.resolve()
    run_record = read_json(deliverables_dir / "evidence" / "run.json")
    if run_record.get("status") not in {"PASS", "BLOCKED"}:
        raise RuntimeError("Normalized evidence package is missing or invalid; refusing to stage files.")
    stage_batch(args.content_post_dir.resolve(), candidates=candidates, company=company, website=website,
                batch_id=batch_id, source_run=batch_id, source_commit=source_commit,
                deliverables_dir=deliverables_dir, run_record=run_record)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as stream:
            stream.write("## Content-post batch staged\n\n- Three generation-approved candidates and one assignment were committed together to `content-post/main`.\n")


if __name__ == "__main__":
    main()
