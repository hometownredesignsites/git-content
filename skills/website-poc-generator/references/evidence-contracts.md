# ChatGPT-native deliverables and evidence

This evidence contract is limited to what the active ChatGPT session can create and verify. Do not require the workflow's normalized full-parity schema, repository validators, official 27-check suite, external image-review request, or other-app handoff.

## Deliverables

Save these independent files at the output root:

- `candidate-forty.html`
- `candidate-landed.html`
- `candidate-story.html`

Include `evidence/native-qa.json`, `evidence/index.md`, and candidate-specific QA artifacts. A ZIP may package these deliverables for download. Do not include temporary HTML copies, image payloads, debug transfer chunks, or unverified runner source.

Also maintain `evidence/run-state.json` as a resumable checkpoint. Update it after each completed phase and each candidate write/QA batch with the run ID, phase statuses, last completed candidate/viewport, artifact paths, and verified SHA-256 values. On a transient Python/analysis-service interruption, resume in the same output directory from this checkpoint after re-hashing referenced artifacts. This checkpoint records progress only; interrupted or unrun checks must never be represented as passing.

The checkpoint and output directory are local to the runtime that created them; they do not provide cross-chat, cross-account, or cross-worker persistence. Resume only when the current invocation can read the same directory and verify every referenced artifact. If a fresh runtime cannot access those files, mark the previous run `INCOMPLETE / NOT RESUMABLE`; for a simulation, begin a new run with a new run ID and the required fresh output preflight. Never carry forward prior paths, hashes, or phase results as evidence for the new run.

For source-present forms, also include focused `contact-desktop.png` and `contact-mobile.png` screenshots under each candidate's evidence directory. Omit these two files when the source has no contact form.

For legacy queue-worker publication, stage evidence only on the existing private `git-content-private:temp` branch under `evidence/<job-id>/epoch-<claim-epoch>/`. Reuse this branch for every run; do not create per-run evidence branches. The legacy `manifest.json` records the exact job ID and epoch, creation and seven-day expiry timestamps, and every payload file's byte count and SHA-256. Its `files[].path` values are repository-root-relative and include the full prefix `evidence/<job-id>/epoch-<claim-epoch>/`. The simplified `in-progress-file-v1` mode uses `evidence/<job-id>/lock-<lock-id>/` and records `lock_id` instead of `claim_epoch`; this format is inactive until the private schema and verifier support it and the live assignment advertises the mode. Do not publish a lock-mode manifest before that migration. List payload files only; do not list `manifest.json` inside its own `files` array. A weekly public `git-content` Action prunes expired entries and rewrites only this dedicated branch. The temp branch is a retention transport; it is not `content-post`, not the durable results branch, and not a GitHub Actions artifact. Branch rewriting removes expired data from reachable history but may not immediately reclaim GitHub's unreachable objects.

```text
website-poc-output/
  candidate-forty.html
  candidate-landed.html
  candidate-story.html
  evidence/
    index.md
    native-qa.json
    forty/desktop.png
    forty/mobile.png
    forty/contact-desktop.png
    forty/contact-mobile.png
    landed/desktop.png
    landed/mobile.png
    landed/contact-desktop.png
    landed/contact-mobile.png
    story/desktop.png
    story/mobile.png
    story/contact-desktop.png
    story/contact-mobile.png
```

Only list files that were actually written and verified. Use the user's requested output folder when specified; otherwise use a fresh run-specific directory in the session's documented downloadable output location. Verify that both the output root and `evidence/` are writable by creating, reading, comparing, and deleting a canary file before generation. Catch filesystem errors. If output storage is denied, report `output_storage: BLOCKED` in the response and stop; the denied location cannot hold an error JSON, and no evidence package may be claimed.

## `native-qa.json`

Record:

- `schema_version`, `run_id`, `created_at`, `source_url`, `runtime_profile: "chatgpt_native"`, and `native_qa_status` (`PASS`, `FAIL`, `PARTIAL`, or `BLOCKED`).
- For a legacy queue-worker assignment, the exact supplied `job_id` and integer `claim_epoch`. For the simplified lock protocol, use the exact `job_id` and `lock_id` from the live lock. Preserve whichever identifiers the active protocol supplies; do not derive or change them during retries. Standalone skill runs without queue context may omit them.
- One candidate entry per template with final path, byte count, SHA-256, static check results, browser/version when available, desktop/tablet/mobile measurements, interaction results, desktop/mobile viewport screenshots, focused contact-section screenshots when a source form exists, failures, and repairs.
- Session capability results for Python, Playwright, Chromium, exact-byte rendering, viewport control, screenshot capture, and screenshot pixel inspection.
- `image_content_status: "UNVERIFIED"` with a short reason when images could not be inspected. This is informational and not a candidate blocking check.
- Source-research limitations, including an unverified source contact form, in `evidence/index.md`. For an unverified form, the candidate must follow the form-free safe fallback in [QA requirements](qa-requirements.md). This records a fidelity limitation; it is not a native rendering/interaction QA check.

Each check reports `PASS`, `FAIL`, `BLOCKED`, or `UNVERIFIED`, a short result, and evidence such as a selector, measured value, file path, or runtime error. Do not include official-suite fields or claim repository validator execution.

### Legacy queue publisher compatibility

The current scheduled publisher validates the epoch-based shape below. It
remains authoritative until the private job/assignment schemas and public
verifier are migrated to accept `lock_id` manifests. Do not use this shape to
signal a simplified lock-mode run.

For every queue-worker run, use this exact top-level and per-candidate shape in `native-qa.json`; the scheduled worker's GitHub publisher validates this record before writing, and the local publisher validator uses the same contract. Retain the fuller measurements and evidence alongside these fields:

```json
{
  "native_qa_status": "PASS",
  "finished_checks": true,
  "job_id": "<supplied-job-id>",
  "claim_epoch": 1,
  "source_url": "<verified-source-url>",
  "candidate_results": [
    {
      "slot_id": "forty",
      "final_path": "candidate-forty.html",
      "bytes": 12345,
      "sha256": "0000000000000000000000000000000000000000000000000000000000000000",
      "status": "PASS",
      "static_check_status": "PASS",
      "static_errors": [],
      "failures": [],
      "viewports": [
        {"name": "desktop", "status": "PASS", "errors": []},
        {"name": "tablet", "status": "PASS", "errors": []},
        {"name": "mobile", "status": "PASS", "errors": []}
      ],
      "checks": [
        {"name": "exact_saved_bytes_and_static_requirements", "status": "PASS"},
        {"name": "browser_viewport_and_interaction_matrix", "status": "PASS"},
        {"name": "rendered_template_credits_absent", "status": "PASS"}
      ]
    },
    {
      "slot_id": "landed",
      "final_path": "candidate-landed.html",
      "bytes": 23456,
      "sha256": "1111111111111111111111111111111111111111111111111111111111111111",
      "status": "PASS",
      "static_check_status": "PASS",
      "static_errors": [],
      "failures": [],
      "viewports": [
        {"name": "desktop", "status": "PASS", "errors": []},
        {"name": "tablet", "status": "PASS", "errors": []},
        {"name": "mobile", "status": "PASS", "errors": []}
      ],
      "checks": [
        {"name": "exact_saved_bytes_and_static_requirements", "status": "PASS"},
        {"name": "browser_viewport_and_interaction_matrix", "status": "PASS"},
        {"name": "rendered_template_credits_absent", "status": "PASS"}
      ]
    },
    {
      "slot_id": "story",
      "final_path": "candidate-story.html",
      "bytes": 34567,
      "sha256": "2222222222222222222222222222222222222222222222222222222222222222",
      "status": "PASS",
      "static_check_status": "PASS",
      "static_errors": [],
      "failures": [],
      "viewports": [
        {"name": "desktop", "status": "PASS", "errors": []},
        {"name": "tablet", "status": "PASS", "errors": []},
        {"name": "mobile", "status": "PASS", "errors": []}
      ],
      "checks": [
        {"name": "exact_saved_bytes_and_static_requirements", "status": "PASS"},
        {"name": "browser_viewport_and_interaction_matrix", "status": "PASS"},
        {"name": "rendered_template_credits_absent", "status": "PASS"}
      ]
    }
  ]
}
```

The JSON is a shape example only; replace every illustrative value with measured values from the current run. Include one `candidate_results` entry for each `slot_id` (`forty`, `landed`, `story`) with its matching filename, final byte count, and SHA-256. Include all three named viewports and all required check names for every candidate. Any failed, blocked, missing, duplicate, or unrun required check prevents `native_qa_status: PASS` and `finished_checks: true`. Preserve exact claim provenance and do not synthesize QA fields after the checks; the publisher validates this record and re-reads the files before writing them.

## Final consistency

Re-read each delivered HTML file as bytes after QA and confirm its byte count and SHA-256 still match the report. If a file changed, rerun affected checks and replace stale screenshots. Confirm all three files exist and that every evidence path resolves. `native_qa_status: PASS` means only the static and in-session layout/geometry/interaction checks in [QA requirements](qa-requirements.md) passed; it does not imply image-content approval.
