# ChatGPT-native candidates and evidence

This contract describes the files the active ChatGPT worker can produce and
verify. Do not require repository validators, official-suite parity, external
image review, or an unrelated toolchain.

## Output files

Save these standalone documents at the output root:

- `candidate-forty.html`
- `candidate-landed.html`
- `candidate-story.html`
- `evidence/native-qa.json` as the single published evidence document
- `evidence/index.md` as a local-only readable companion, generated from the JSON when useful
- Candidate-specific viewport and contact screenshots when the runtime and publication route support them. Capture and inspect screenshots for QA when supported; if the GitHub tool cannot accept their exact local bytes, keep them in the local deliverable and mark them `local_only` in `native-qa.json` and `index.md`.
- `evidence/run-state.json` as a mutable local-only checkpoint; never include it as a separate manifest entry or upload it.

The checkpoint records the current `job_id`, `lock_id`, local output path,
last completed phase, `publication_capability` and the inspected tool/schema
or authorized bridge, `recovery_mode`, `candidate_generation_status`,
`first_candidate_saved`, and any `stop_code`. It also records each candidate's
path/byte count/SHA-256, publication status, and QA status at candidate-and-
viewport granularity. Keep a publication
ledger with one entry per required file: repository path, local byte count and
SHA-256, expected Git blob SHA, returned GitHub blob SHA, and upload status.
Write each returned SHA and comparison result into the checkpoint immediately,
before making the next upload call. For every check
unit, record its check IDs, candidate digest, viewport (when applicable),
status (`PASS`, `FAIL`, `BLOCKED`, or `INTERRUPTED`), result/evidence paths,
and completion time. For a harness or upload error, also record the error type,
message, relevant traceback or tool response, expected/actual blob IDs where
applicable, and the next recovery action. If no upload call was issued, mark
that file `NOT ATTEMPTED` and record the exact missing tool capability; never
label it as a GitHub rejection. Keep completed results when a later
unit fails; a checkpoint records progress and never upgrades incomplete work
to PASS. A continuation can reuse it only if those job and lock IDs still
match the live private inbox and `current-todo/in-progress.json`. A new chat
without the same local checkpoint starts fresh and does not assume ownership
of an existing lock.

For queue work, publish the HTML candidates immediately after the minimum
pre-upload gate, before full browser QA, to the assigned private results path:

`results/<result_slug>/run-<job-id>-lock-<lock-id>/`

This candidate checkpoint is a required publication stage, not an optional
recovery suggestion. Upload all three HTML files together before proceeding
to full browser QA. Do not finish a queue run with candidate files only in
local storage. Create one GitHub blob per file, passing the complete
runtime-generated base64 as the action's `content` string. Supplying the
unchanged Python result as the next tool argument is the required handoff; it
is the intended route and does not require a separate file bridge.
A presumed size or encoding limitation is not a reason to skip the call.

After full QA, publish evidence to the existing private `temp` branch under:

`evidence/<job-id>/lock-<lock-id>/`

The manifest lists every required verifier evidence file except itself, using
repository-root-relative paths. Each entry includes exact byte count and
SHA-256. Screenshots are optional supplemental files and must never be listed
in the manifest. Include the job ID and lock ID, `created_at_utc`, and an
`expires_at_utc` exactly seven days later. The weekly public Action prunes
expired entries from the existing `temp` branch. Never create a new evidence
branch or put customer data in the public repository.

After QA passes, publish the composite `native-qa.json` and its separate
`manifest.json`; these are the only required evidence blobs. Do not finish
with required evidence only in local storage, or with only the HTML checkpoint
published. Use one GitHub blob call for `native-qa.json` and one for the
manifest, then create the complete tree and commit on the existing `temp`
branch. If a write explicitly fails or returns no blob SHA, correct the
request and retry once. On a persistent actual GitHub error, preserve
successful writes and exact error details, resume the missing stage under a
valid lock, and withhold the nonce until both private ref updates succeed.

### No bundle or packaging prerequisite

Create one composite `native-qa.json` containing the verifier-required QA
fields plus named `source_summary`, `repair_history`, and `run_state_snapshot`
sections. Keep the exact verifier fields and candidate results at the JSON
top level; additional sections must not replace, rename, or weaken them. Put
each candidate's repair history in `repair_history`, source citations and
limitations in `source_summary`, and the final resumable checkpoint snapshot
in `run_state_snapshot`. Keep updating the separate local `run-state.json`
during work; the snapshot is captured when the composite evidence is
finalized.

Do not create separate `repairs.json` or upload `run-state.json` or
`index.md`. The index may be generated locally from the composite JSON for
human review. The manifest lists exactly the required published evidence
payload, `evidence/<job-id>/lock-<lock-id>/native-qa.json`; it excludes itself
and all local-only files and screenshots. The manifest remains a separate
required upload because it cannot list its own digest. A ZIP or other
packaging step is unnecessary and must never gate these two uploads.

### Exact file-to-blob transfer

Use this same per-file gate for candidates and required evidence. Process **one file at a time** and update the checkpoint before moving on:

`READ_VERIFIED → PAYLOAD_RETURNED → BLOB_CALL_ISSUED → SHA_MATCHED`

Read each finalized file as raw bytes. Compute its byte count, manifest SHA-256 when applicable, and expected Git blob SHA from those bytes. Base64-encode that same byte buffer. Do not read as text, reserialize JSON, normalize line endings, or reconstruct content from a report or preview. A local base64 decode-and-compare may be used as an optional sanity check, but is not a publication gate; the returned Git blob SHA matching the expected SHA computed from the raw bytes is the authoritative end-to-end integrity check.

```python
import base64
import hashlib

raw = path.read_bytes()
payload = base64.b64encode(raw).decode("ascii")
expected_blob_sha = hashlib.sha1(
    b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw
).hexdigest()
payload  # Return this complete value in the intermediate tool result.
```

Python reads the file; the GitHub connector receives the payload. Separate filesystem access is expected, and a local-path argument is unnecessary when `create_blob` accepts `content` with base64 encoding. After Python returns the complete payload, immediately pass that exact value unchanged as `create_blob.content` with `encoding: base64`. This string argument is the actual file transfer through the GitHub API. Passing it unchanged is the intended tool-value handoff; no other bridge is needed. The returned Git blob SHA matching the expected SHA is the end-to-end byte-integrity check; do not read the remote file back as text to compare representations. Do not include the payload in user-facing status or final text.

For every file, checkpoint: path, byte count, SHA-256, expected blob SHA, whether the complete payload appeared in the Python result, whether `create_blob` was called, attempt number, exact tool response, returned blob SHA, and status. A complete payload in the Python result requires an immediate blob call; do not stop between these steps or treat separate runtimes, an unavailable path argument, or a shortened preview as blockers.

Use `NOT ATTEMPTED` only when no blob call was issued. It requires a concrete reason, such as the Python result demonstrably omitting/truncating the payload, the content field being absent, or the lock no longer authorizing writes. Record the exact observed evidence. Do not call that a GitHub rejection unless GitHub returned an error. If the Python output is incomplete, make one bounded fresh per-file encoding/output attempt; if it remains incomplete, record the observed output limit and use only a documented, already-authorized raw-byte bridge if available. A statement that no safe file-to-function bridge exists is insufficient when the schema already accepts string `content`; the string argument is the documented transfer route and must be attempted.

If a call returns an error, no SHA, or a SHA different from the expected Git blob SHA, preserve the exact response and retry once using a newly generated payload from the authoritative saved bytes. A returned SHA is accepted only when it matches. If the retry also fails, mark only that file `BLOCKED` and continue the remaining files. Never add a mismatched or unverified blob to a tree. A preview that looks truncated is not a mismatch; compare the returned SHA. Preserve matching blobs and create the required tree/commit/ref update only when every required file has a matching blob SHA. Withhold the nonce until both private ref updates succeed.

The expected Git blob SHA (GitHub uses SHA-1 for these repositories) is distinct from the manifest SHA-256. Never change a manifest digest to match an unexpected remote blob. If an authoritative saved file intentionally changes, recompute its metadata and rebuild the manifest; if a candidate changes after QA, rerun the affected QA before publication. The verifier checks committed bytes against the manifest SHA-256 values.

Screenshot retention is best-effort:

attempt at most one upload per screenshot, passing runtime-generated base64
directly as the tool argument without manually transcribing or reconstructing
it. Add successful screenshot blobs under
`evidence/<job-id>/lock-<lock-id>/optional-screenshots/`, but never list them
in the manifest. If an upload cannot be made or fails, keep the screenshot
local, mark it `local_only` in `native-qa.json`, disclose it in `index.md`,
and continue without retrying. Screenshot upload status must not block the
required evidence commit or nonce; the verifier does not require screenshot
files and ignores unlisted screenshot copies. Publish candidates first,
finish QA and the manifest, publish required evidence, then send the public
nonce after both private ref-update calls succeed. The verifier checks every
manifest-listed file, the full native QA report, and the exact candidate
bytes. If verification fails, it leaves the job incomplete for automatic
lock-expiry recovery; the worker does not perform duplicate readback or
inspect the Action run.

## `native-qa.json`

Record `schema_version`, `run_id`, `created_at`, `source_url`,
`runtime_profile: "chatgpt_native"`, `native_qa_status`, and the exact
`job_id` and current `lock_id` for queue work. Include one result for each
template with final filename, byte count, SHA-256, static checks, browser and
version when available, desktop/tablet/mobile results, interactions,
screenshots, failures, and repairs. Record Python, Playwright, Chromium,
rendering, byte-integrity, and screenshot capabilities actually used.

Keep the required verifier fields at the top level and include these additional
sections in the same JSON: `source_summary` (verified facts, sources, and
limitations), `repair_history` (all candidate repairs and their before/after
digests), and `run_state_snapshot` (job/lock IDs, last completed phase,
publication states, and next recovery action). These sections consolidate
information that used to be split across files. They do not change the
verifier's required top-level QA shape.

Keep the complete candidate results required by the verifier inline in
`native-qa.json`; do not replace them with sidecar references. It must include
`finished_checks: true`, `job_id`, `lock_id`, a source URL matching the queued
website, and `native_qa_status: "PASS"`. `candidate_results` must contain
Forty, Landed, and Story exactly once. Match the verifier's wire format below;
semantically equivalent fields such as `final_filename`, separate
`desktop`/`tablet`/`mobile` objects, or `required_check_ids` do not satisfy it.
The public finalizer reads the named fields and rejects a report that uses a
different shape.

```json
{
  "schema_version": 1,
  "finished_checks": true,
  "job_id": "<live-job-id>",
  "lock_id": "<live-lock-id>",
  "source_url": "<queued-website-url>",
  "native_qa_status": "PASS",
  "candidate_results": [
    {
      "slot_id": "forty",
      "template": "Forty",
      "status": "PASS",
      "static_check_status": "PASS",
      "failures": [],
      "static_errors": [],
      "filename": "candidate-forty.html",
      "byte_count": 0,
      "sha256": "<sha256-of-exact-final-html-bytes>",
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

The example shows one candidate; include exactly three entries and substitute
the corresponding values for `forty`, `landed`, and `story`, with their exact
final filenames. `byte_count` and `sha256` must describe the frozen HTML bytes
that were QA-tested and uploaded. Preserve the detailed QA fields (browser,
interactions, screenshots, repairs, and per-check evidence) alongside these
required fields; do not replace the required fields with a summary or sidecar
reference. Only write `PASS` for a check that actually ran and passed.

Before publishing evidence or sending the nonce, perform a local shape gate on
the saved `native-qa.json`: require `finished_checks` to be boolean `true`;
require the exact job, lock, and source host; require the three unique
lowercase `slot_id` values; require `status` and `static_check_status` to be
`PASS`, both failure arrays to be empty, and `filename`, `byte_count`, and
`sha256` to match each final HTML file; require a `viewports` list with exactly
the three named passing entries and empty `errors`; and require a `checks` list
containing the three exact passing check names above. Save and parse the JSON
again after writing it. If any shape or value is wrong, correct the report
from actual saved QA results before publication. Do not send the nonce until
the verifier-shaped report, required evidence, and candidates have all been
published successfully.

A 22,620-character base64 payload is not itself a failure; call the GitHub
tool with the full file. Only an explicit tool error should block the write.

Set `image_content_status` to `UNVERIFIED` with a short reason when image
pixels were unavailable. This is informational: it does not block otherwise
passing layout and interaction QA. State source limitations in `index.md`.
Only report files and checks that were actually completed. A required failed
or unrun check prevents `native_qa_status: PASS`.

After QA, read each final HTML file as bytes and confirm the reported size and
SHA-256. Any edit invalidates affected QA until rerun. The worker sends the
public nonce only after all three candidates and the full seven-day evidence
package are published successfully. The public verifier then checks the
current lock, manifest, every evidence digest, and exact candidate bytes before
completing the job and removing the lock and assignment.
