#!/usr/bin/env python3
"""Assign complete batches, reconcile returns, and sync promotion progress."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from zoneinfo import ZoneInfo


LEDGER_REL = Path("automation/batch-ledger.json")
SITE_SLUG_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
BATCH_RE = re.compile(r"(\d+)-(\d+)")
MAX_ASSIGNMENTS_PER_DAY = 3


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(["git", *args], cwd=repo, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and result.returncode:
        raise RuntimeError(f"Git operation failed: {args[0]}")
    return result


def read_json(data: bytes | Path | None) -> dict:
    if data is None:
        return {}
    if isinstance(data, Path):
        try:
            data = data.read_bytes()
        except OSError:
            return {}
    try:
        value = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def valid_html(data: bytes | None) -> bool:
    if data is None:
        return False
    try:
        source = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return False
    return bool(re.search(r"(?is)(<!doctype\s+html|<html\b)", source)
                and re.search(r"(?is)</html>\s*$", source))


def queued_candidate(assignment_path: Path, assignment: dict, number: int) -> bytes | None:
    record = assignment.get("candidates", {}).get(str(number), {})
    filename = str(record.get("input_file", ""))
    if filename != f"concept-{number}.html":
        return None
    path = assignment_path.parent / filename
    if not path.is_file():
        return None
    data = path.read_bytes()
    if not valid_html(data):
        return None
    digest = record.get("source_sha256")
    if digest and digest != hashlib.sha256(data).hexdigest():
        return None
    return data


def batch_order(value: str) -> tuple[int, int]:
    match = BATCH_RE.fullmatch(value)
    if not match:
        raise ValueError("Invalid content-post batch ID")
    return int(match.group(1)), int(match.group(2))


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_ref(repo: Path, ref: str, path: str) -> bytes | None:
    result = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=repo,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return result.stdout if result.returncode == 0 else None


def load_ledger(repo: Path) -> dict:
    path = repo / LEDGER_REL
    if not path.is_file():
        return {"schema_version": 1, "updated_at_utc": None,
                "assignment_timezone": "America/New_York", "active_task_id": None,
                "assignments_by_date": {}, "tasks": {}}
    ledger = read_json(path.read_bytes())
    if ledger.get("schema_version") != 1 or not isinstance(ledger.get("tasks"), dict):
        raise ValueError("The batch ledger has an unsupported or invalid schema")
    ledger.setdefault("assignments_by_date", {})
    return ledger


def make_batch_assignment(slug: str, batch_id: str, metas: dict[int, dict], company: str,
                          website: str) -> dict:
    source_run = str(metas[1].get("source_run", ""))
    source_commit = str(metas[1].get("source_commit", ""))
    queued_at = str(metas[1].get("queued_at_utc", "")) or utc_now()
    candidates = {}
    for number in (1, 2, 3):
        metadata = metas[number]
        candidates[str(number)] = {
            "input_file": f"concept-{number}.html",
            "source_candidate": str(metadata.get("source_candidate", "")),
            "source_run": str(metadata.get("source_run", source_run)),
            "source_commit": str(metadata.get("source_commit", source_commit)),
        }
    return {
        "schema_version": 1,
        "task_id": f"{slug}--{batch_id}",
        "site_slug": slug,
        "company": company,
        "website": website,
        "batch_id": batch_id,
        "source_run": source_run,
        "source_commit": source_commit,
        "queued_at_utc": queued_at,
        "candidates": candidates,
    }


def discover_main_batches(repo: Path) -> dict[str, dict]:
    discovered = {}
    sites = repo / "sites"
    if not sites.is_dir():
        return discovered
    for assignment_path in sites.glob("*/queue/*/assignment.json"):
        assignment = read_json(assignment_path.read_bytes())
        slug = str(assignment.get("site_slug", ""))
        batch_id = str(assignment.get("batch_id", ""))
        if (not SITE_SLUG_RE.fullmatch(slug) or assignment_path.parts[-4] != slug
                or not BATCH_RE.fullmatch(batch_id) or assignment_path.parts[-2] != batch_id):
            continue
        if assignment.get("task_id") != f"{slug}--{batch_id}":
            continue
        if not assignment.get("company") or not assignment.get("website"):
            continue
        candidate_meta = assignment.get("candidates", {})
        candidate_states = {}
        valid = True
        for number in (1, 2, 3):
            item = candidate_meta.get(str(number), {})
            relative = str(item.get("input_file", f"concept-{number}.html"))
            data = queued_candidate(assignment_path, assignment, number)
            if relative != f"concept-{number}.html" or data is None:
                valid = False
                break
            candidate_states[str(number)] = {
                "status": "queued",
                "source_path": (assignment_path.parent / relative).relative_to(repo).as_posix(),
                "source_candidate": str(item.get("source_candidate", "")),
                "source_run": str(item.get("source_run", assignment.get("source_run", ""))),
                "source_commit": str(item.get("source_commit", assignment.get("source_commit", ""))),
            }
        if not valid:
            continue
        task_id = assignment["task_id"]
        discovered[task_id] = {
            "task_id": task_id, "site_slug": slug, "batch_id": batch_id,
            "company": str(assignment["company"]).strip(),
            "website": str(assignment["website"]).strip(),
            "queued_at_utc": str(assignment.get("queued_at_utc", "")),
            "status": "queued", "candidates": candidate_states,
        }
    return discovered


def merge_discovered(ledger: dict, discovered: dict[str, dict]) -> bool:
    changed = False
    tasks = ledger["tasks"]
    for task_id, candidate in discovered.items():
        prior = tasks.get(task_id)
        if prior is None:
            tasks[task_id] = candidate
            changed = True
        elif prior.get("status") == "queued":
            before = json.dumps(prior.get("candidates", {}), sort_keys=True)
            for number, candidate_item in candidate["candidates"].items():
                prior.setdefault("candidates", {})[number] = candidate_item
            changed = changed or before != json.dumps(prior.get("candidates", {}), sort_keys=True)
    return changed


def validate_batch_return(todo: Path, assignment: dict, task: dict) -> tuple[dict, dict[int, bytes]] | None:
    metadata_path = todo / "revised" / "metadata.json"
    if not metadata_path.is_file():
        return None
    metadata = read_json(metadata_path.read_bytes())
    identity = ("task_id", "site_slug", "company", "website", "batch_id")
    if any(metadata.get(key) != assignment.get(key) or metadata.get(key) != task.get(key) for key in identity):
        return None
    if metadata.get("schema_version") != 1:
        return None
    claim = read_json(todo / "claim.json")
    if (claim.get("task_id") != task["task_id"] or claim.get("status") != "returned"
            or not metadata.get("worker_id") or metadata.get("worker_id") != claim.get("claimed_by")):
        return None
    candidates = metadata.get("candidates", {})
    if set(candidates) != {"1", "2", "3"}:
        return None
    files = {}
    for number in (1, 2, 3):
        record = candidates[str(number)]
        if record.get("output_file") != f"concept-{number}.html":
            return None
        path = todo / "revised" / record["output_file"]
        if not path.is_file():
            return None
        content = path.read_bytes()
        if not valid_html(content):
            return None
        # The dispatcher is the authority for output digests. Workers may not
        # have a reliable local hashing runtime, so derive SHA-256 from the
        # exact bytes committed in todo-current and normalize metadata here.
        record["sha256"] = hashlib.sha256(content).hexdigest()
        assignment_record = assignment.get("candidates", {}).get(str(number), {})
        for field in ("source_candidate", "source_run", "source_commit"):
            if record.get(field, "") != assignment_record.get(field, ""):
                return None
        files[number] = content
    return metadata, files


def reconcile_current(repo: Path, ledger: dict) -> bool:
    task_id = ledger.get("active_task_id")
    task = ledger.get("tasks", {}).get(task_id)
    if not task or task.get("status") != "assigned":
        return False
    todo = repo / "todo-current"
    assignment_path = todo / "assignment.json"
    if not assignment_path.is_file():
        return False
    assignment = read_json(assignment_path.read_bytes())
    if assignment.get("task_id") != task_id or assignment.get("batch_id") != task.get("batch_id"):
        return False
    result = validate_batch_return(todo, assignment, task)
    if result is None:
        return False
    metadata, files = result
    target = repo / "sites" / task["site_slug"] / "revised" / task["batch_id"]
    target.mkdir(parents=True, exist_ok=True)
    for number, content in files.items():
        (target / f"concept-{number}.html").write_bytes(content)
        candidate = task["candidates"][str(number)]
        candidate["status"] = "revision_received"
        candidate["received_at_utc"] = str(metadata.get("completed_at_utc", "")) or utc_now()
    (target / "metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    task["status"] = "ready_for_promotion"
    task["received_at_utc"] = utc_now()
    ledger["active_task_id"] = None
    return True


def ensure_active_inbox(repo: Path, ledger: dict) -> bool:
    """Rebuild the active inbox from its immutable main-branch queue when needed."""
    task_id = ledger.get("active_task_id")
    task = ledger.get("tasks", {}).get(task_id)
    if not task or task.get("status") != "assigned":
        return False
    todo = repo / "todo-current"
    existing = read_json(todo / "assignment.json") if (todo / "assignment.json").is_file() else {}
    if existing.get("task_id") == task_id:
        return False
    source_assignment_path = repo / "sites" / task["site_slug"] / "queue" / task["batch_id"] / "assignment.json"
    source_assignment = read_json(source_assignment_path) if source_assignment_path.is_file() else {}
    if source_assignment.get("task_id") != task_id:
        raise ValueError(f"The active task has no immutable main-branch queue: {task_id}")
    if todo.exists():
        shutil.rmtree(todo)
    (todo / "inputs").mkdir(parents=True)
    (todo / "revised").mkdir()
    for number in (1, 2, 3):
        content = queued_candidate(source_assignment_path, source_assignment, number)
        if content is None:
            raise ValueError(f"The active task is missing valid candidate {number}")
        (todo / "inputs" / f"concept-{number}.html").write_bytes(content)
    active = dict(source_assignment)
    active.update({
        "input_directory": "todo-current/inputs",
        "output_directory": "todo-current/revised",
        "assigned_at_utc": str(task.get("assigned_at_utc", "")) or utc_now(),
        "worker_status": "waiting",
    })
    (todo / "assignment.json").write_text(json.dumps(active, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (todo / "claim.json").write_text(json.dumps({
        "schema_version": 1, "task_id": task_id, "status": "unclaimed",
        "claimed_by": None, "claimed_at_utc": None, "lease_expires_at_utc": None,
    }, indent=2) + "\n", encoding="utf-8")
    return True


def recover_active_inbox(repo: Path, ledger: dict, timezone_name: str) -> bool:
    """Restore ledger assignment state when an inbox commit outlived its ledger update."""
    if ledger.get("active_task_id"):
        return False
    todo = repo / "todo-current"
    assignment_path = todo / "assignment.json"
    if not assignment_path.is_file():
        return False
    assignment = read_json(assignment_path.read_bytes())
    task_id = str(assignment.get("task_id", ""))
    task = ledger.get("tasks", {}).get(task_id)
    if not task or task.get("status") not in {"queued", "assigned"}:
        return False
    for field in ("task_id", "site_slug", "batch_id", "company", "website"):
        if assignment.get(field) != task.get(field):
            return False
    claim = read_json(todo / "claim.json") if (todo / "claim.json").is_file() else {}
    if claim.get("task_id") != task_id or claim.get("status") not in {"unclaimed", "claimed", "returned"}:
        return False
    source_assignment_path = repo / "sites" / task["site_slug"] / "queue" / task["batch_id"] / "assignment.json"
    source_assignment = read_json(source_assignment_path) if source_assignment_path.is_file() else {}
    if source_assignment.get("task_id") != task_id:
        return False
    for number in (1, 2, 3):
        queued = queued_candidate(source_assignment_path, source_assignment, number)
        input_path = todo / "inputs" / f"concept-{number}.html"
        if queued is None or not input_path.is_file() or input_path.read_bytes() != queued:
            return False

    assigned_at = str(assignment.get("assigned_at_utc", "")) or utc_now()
    task["status"] = "assigned"
    task["assigned_at_utc"] = assigned_at
    for number in (1, 2, 3):
        candidate = task.setdefault("candidates", {}).setdefault(str(number), {})
        if candidate.get("status") == "queued":
            candidate["status"] = "assigned"
        candidate.setdefault("assigned_at_utc", assigned_at)
    ledger["active_task_id"] = task_id
    try:
        assigned_day = datetime.fromisoformat(assigned_at.replace("Z", "+00:00")).astimezone(
            ZoneInfo(timezone_name)
        ).date().isoformat()
    except (ValueError, TypeError):
        assigned_day = datetime.now(ZoneInfo(timezone_name)).date().isoformat()
    counts = ledger.setdefault("assignments_by_date", {})
    counts[assigned_day] = max(1, int(counts.get(assigned_day, 0)))
    return True


def sync_promotions(repo: Path, ledger: dict) -> bool:
    changed = False
    for task in ledger["tasks"].values():
        if task.get("status") not in {"ready_for_promotion", "assigned"}:
            continue
        site = repo / "sites" / task["site_slug"] / "chatgpt"
        progress_path = site / "progress.json"
        marker_path = site / "ready-for-cloudflare.json"
        if not progress_path.is_file():
            continue
        progress = read_json(progress_path.read_bytes())
        batch_id = task.get("batch_id")
        if progress.get("batch_id") != batch_id:
            continue
        states = progress.get("candidates", {})
        for number in (1, 2, 3):
            if (states.get(str(number), {}).get("batch_id") == batch_id
                    and states.get(str(number), {}).get("status") == "revised_ready"):
                candidate = task.get("candidates", {}).get(str(number), {})
                if candidate.get("status") != "promoted":
                    candidate["status"] = "promoted"
                    candidate["promoted_at_utc"] = str(progress.get("updated_at_utc", ""))
                    changed = True
        if (progress.get("ready_for_cloudflare") is True and marker_path.is_file()
                and all(task["candidates"].get(str(number), {}).get("status") == "promoted" for number in (1, 2, 3))):
            if task.get("status") != "promoted":
                task["status"] = "promoted"
                task["promoted_at_utc"] = str(progress.get("updated_at_utc", ""))
                changed = True
    return changed


def assign_next(repo: Path, ledger: dict, today: str) -> bool:
    if ledger.get("active_task_id"):
        return False
    counts = ledger.setdefault("assignments_by_date", {})
    if not counts and ledger.get("last_assignment_date"):
        counts[ledger["last_assignment_date"]] = 1
    if int(counts.get(today, 0)) >= MAX_ASSIGNMENTS_PER_DAY:
        return False
    blocked_sites = {
        task.get("site_slug") for task in ledger["tasks"].values()
        if task.get("status") in {"assigned", "ready_for_promotion"}
    }
    queued = [task for task in ledger["tasks"].values()
              if task.get("status") == "queued" and task.get("site_slug") not in blocked_sites]
    queued.sort(key=lambda item: (batch_order(item["batch_id"]), item["site_slug"]))
    if not queued:
        return False
    task = queued[0]
    assignment_path = repo / "sites" / task["site_slug"] / "queue" / task["batch_id"] / "assignment.json"
    assignment = read_json(assignment_path.read_bytes())
    if assignment.get("task_id") != task["task_id"]:
        raise ValueError(f"Queued batch assignment is missing or mismatched for {task['task_id']}")
    todo = repo / "todo-current"
    if todo.exists():
        shutil.rmtree(todo)
    (todo / "inputs").mkdir(parents=True)
    (todo / "revised").mkdir()
    for number in (1, 2, 3):
        content = queued_candidate(assignment_path, assignment, number)
        if content is None:
            raise ValueError(f"Queued candidate {number} is missing or invalid")
        (todo / "inputs" / f"concept-{number}.html").write_bytes(content)
    active = dict(assignment)
    active["input_directory"] = "todo-current/inputs"
    active["output_directory"] = "todo-current/revised"
    active["assigned_at_utc"] = utc_now()
    active["worker_status"] = "waiting"
    (todo / "assignment.json").write_text(json.dumps(active, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (todo / "claim.json").write_text(json.dumps({
        "schema_version": 1, "task_id": task["task_id"], "status": "unclaimed",
        "claimed_by": None, "claimed_at_utc": None, "lease_expires_at_utc": None,
    }, indent=2) + "\n", encoding="utf-8")
    task["status"] = "assigned"
    task["assigned_at_utc"] = active["assigned_at_utc"]
    for number in (1, 2, 3):
        task["candidates"][str(number)]["status"] = "assigned"
        task["candidates"][str(number)]["assigned_at_utc"] = active["assigned_at_utc"]
    ledger["active_task_id"] = task["task_id"]
    counts[today] = int(counts.get(today, 0)) + 1
    return True


def commit_main(repo: Path, message: str) -> bool:
    git(repo, "add", "-A", "--", LEDGER_REL.as_posix(), "todo-current", "sites")
    if git(repo, "diff", "--cached", "--quiet", check=False).returncode == 0:
        return False
    git(repo, "-c", "user.name=github-actions[bot]", "-c",
        "user.email=41898282+github-actions[bot]@users.noreply.github.com", "commit", "-m", message)
    for attempt in range(5):
        result = git(repo, "push", "origin", "HEAD:refs/heads/main", check=False)
        if result.returncode == 0:
            return True
        git(repo, "fetch", "origin", "+refs/heads/main:refs/remotes/origin/main")
        rebase = git(repo, "rebase", "origin/main", check=False)
        if rebase.returncode:
            git(repo, "rebase", "--abort", check=False)
            raise RuntimeError("Could not safely rebase the batch ledger and inbox after a concurrent main update")
        if attempt == 4:
            raise RuntimeError("Could not push the batch ledger and inbox after repeated main updates")
    return False


def run(repo: Path, mode: str, timezone_name: str) -> dict:
    if git(repo, "status", "--porcelain").stdout.strip():
        raise RuntimeError("The content-post checkout must be clean")
    git(repo, "fetch", "origin", "+refs/heads/main:refs/remotes/origin/main")
    git(repo, "switch", "--force-create", "main", "origin/main")
    ledger = load_ledger(repo)
    changed = merge_discovered(ledger, discover_main_batches(repo))
    inbox_recovered = recover_active_inbox(repo, ledger, timezone_name)
    inbox_rebuilt = ensure_active_inbox(repo, ledger)
    reconciled = reconcile_current(repo, ledger)
    promoted = sync_promotions(repo, ledger)
    today = datetime.now(ZoneInfo(timezone_name)).date().isoformat()
    assigned = assign_next(repo, ledger, today) if mode == "auto" else False
    ledger["updated_at_utc"] = utc_now()
    if changed or inbox_recovered or inbox_rebuilt or reconciled or promoted or assigned:
        ledger_path = repo / LEDGER_REL
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        ledger_path.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        commit_main(repo, "content-post: reconcile batch inbox")
    return {
        "queue_batches": len(discover_main_batches(repo)),
        "task_count": len(ledger["tasks"]),
        "active": ledger.get("active_task_id") is not None,
        "assigned": assigned,
        "reconciled": reconciled,
        "promotions_synced": promoted,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--content-post-dir", type=Path, required=True)
    parser.add_argument("--mode", choices=("auto", "reconcile"), default="auto")
    parser.add_argument("--timezone", default="America/New_York")
    args = parser.parse_args()
    try:
        result = run(args.content_post_dir.resolve(), args.mode, args.timezone)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"Content-post batch orchestration failed ({type(error).__name__}); private identifiers suppressed.", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
