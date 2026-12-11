# ChatGPT-native candidates and evidence

This contract describes the files the active ChatGPT worker can produce and
verify. Do not require repository validators, official-suite parity, external
image review, or an unrelated toolchain.

## Output files

Save these standalone documents at the output root:

- `candidate-forty.html`
- `candidate-landed.html`
- `candidate-story.html`
- `evidence/native-qa.json`
- `evidence/index.md`
- Candidate-specific viewport and contact screenshots when the runtime and publication route support them. Capture and inspect screenshots for QA when supported; if the GitHub tool cannot accept their exact local bytes, keep them in the local deliverable and mark them `local_only` in `native-qa.json` and `index.md`.
- `evidence/run-state.json` as a resumable local checkpoint.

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
local storage. Create one GitHub blob per file and pass the complete
runtime-generated base64 directly to that call; do not manually transcribe,
shorten, or reconstruct payloads. A presumed size or encoding limitation is
not a reason to skip the call.

After full QA, publish evidence to the existing private `temp` branch under:

`evidence/<job-id>/lock-<lock-id>/`

The manifest lists every required verifier evidence file except itself, using
repository-root-relative paths. Each entry includes exact byte count and
SHA-256. Screenshots are optional supplemental files and must never be listed
in the manifest. Include the job ID and lock ID, `created_at_utc`, and an
`expires_at_utc` exactly seven days later. The weekly public Action prunes
expired entries from the existing `temp` branch. Never create a new evidence
branch or put customer data in the public repository.

After QA passes, publishing every required manifest-listed evidence file and
the manifest is also mandatory. Do not finish with required evidence only in
local storage, or with only the HTML checkpoint published. Use one GitHub
blob call per required file, then create the tree and commit on the existing
`temp` branch. If a write explicitly fails or returns no blob SHA, correct the
request and retry once. On a persistent actual GitHub error, preserve
successful writes and exact error details, resume the missing stage under a
valid lock, and withhold the nonce until both private ref updates succeed.

### No bundle or packaging prerequisite

Upload the required files individually from the evidence directory. A ZIP,
transfer bundle, attachment-preparation tool, or other aggregation step is an
optional convenience and must never gate publication. After the evidence
files are final, save `manifest.json` in the evidence directory and upload it
as its own required file; it is intentionally excluded from its own manifest
entries. Iterate over each manifest-listed file and then the manifest,
preparing the base64 payload directly from that file's raw bytes using the
file-to-blob procedure below. Do not wait for or invoke a separate tool to
package the manifest or assemble a bundle. If an optional bundle cannot be
created, continue direct per-file uploads. Only an unavailable required source
file, an actual failed upload after its corrected retry, a changed lock, or
another explicit contract condition can block that file or publication stage.

### Exact file-to-blob transfer

Use the final saved file as the only payload source. Finish writing it first, then read it as raw bytes. Compute the QA/manifest byte count and SHA-256 from those bytes. Generate the upload value from that same byte buffer with base64; do not read as text, reserialize JSON, normalize line endings, or reconstruct from a report, transcript, or tool preview. When Python and GitHub are separate tools, return the complete `payload` in the Python tool result as an intermediate transfer value, then use that exact value unchanged in the GitHub tool call. This internal tool handoff is not user-facing chat and is not manual reconstruction. Do not omit the payload from the tool result on the assumption that a local variable can be shared across tools:

```python
import base64
import hashlib

raw = path.read_bytes()
payload = base64.b64encode(raw).decode("ascii")
assert base64.b64decode(payload, validate=True) == raw
expected_blob_sha = hashlib.sha1(
    b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw
).hexdigest()
payload  # Return this exact value in the intermediate tool result for create_blob.
```

This expected value is GitHub's Git blob object ID (SHA-1 for these GitHub
repositories); it is separate from the manifest's SHA-256. Compute it from the
same raw bytes used for the payload, not from decoded text or reconstructed
JSON.

Never "repair" a mismatch by changing the manifest's expected byte count or
SHA-256 to match an unexpected remote blob. The manifest must describe the
authoritative saved evidence and candidate files. Correct the transfer from
those files; rebuild the manifest only when an authoritative local file was
intentionally changed, then rerun any affected QA.

Before calling GitHub, validate the local encoding step: strict-base64-decode the generated string and confirm the decoded bytes exactly equal the original byte buffer. If this check fails, discard the encoded payload and regenerate it once from the saved raw file. If a reconstructed/intermediate copy has a different SHA-256, do not upload that copy; regenerate from the authoritative saved file and verify the local round-trip. If the saved evidence file itself changed, recompute its metadata and rebuild the manifest from the final saved files. If a candidate changed after QA, rerun the affected QA before publication.

Pass the exact runtime-generated base64 string as `content` to `create_blob` with `encoding: base64`; do not split, trim, append a newline, or edit it. Never include the payload in the user-facing status or final response. **Response rule:** a returned blob SHA is accepted only if it equals the locally computed expected Git blob SHA. Record path, expected SHA, returned SHA, and status immediately. If they differ, GitHub stored different bytes than intended: regenerate base64 from the authoritative saved raw file and retry once. If they still differ, preserve both responses, mark only that file blocked, and continue every remaining required upload and safe task; never add the mismatched blob to a tree. A preview that looks truncated or an argument that is not echoed is not itself a mismatch; compare the SHA values. A response with no SHA or an explicit error also gets one corrected retry. Attempt every required file even if another file's retry fails. Preserve matching successful SHAs. Create the required tree, commit, and ref update only after every required file has a matching SHA; never commit a knowingly incomplete manifest set. The public verifier independently checks committed bytes against the manifest SHA-256 values.

**Pathless tool handoff:** Python is the file reader; the GitHub connector is the blob writer. Separate filesystem access is expected. A local path or file-reference parameter is not needed when `create_blob` accepts `content` and base64 encoding. The required sequence is: (1) read exact bytes and produce/round-trip the complete base64 payload in Python; (2) expose that complete value only in the intermediate Python tool result; (3) immediately pass that exact value, unchanged, as `create_blob.content` with `encoding: base64`; (4) compare the returned blob SHA with the locally computed expected SHA. Do not stop after inspecting the schema, claim a missing path is a blocker, or mark a file `NOT ATTEMPTED` without first trying this handoff. If tool output or an actual GitHub call demonstrably cannot carry the value, record the precise truncation/size/error evidence and use a documented, already-authorized raw-byte bridge if available. Never convert file contents to text. Only report no supported route after this concrete attempt and recovery; do not call it a GitHub rejection unless GitHub returned an error.

Use a finite upload loop: (1) prepare and locally round-trip one file's payload and compute its expected Git blob SHA; (2) call `create_blob`; (3) if returned SHA matches, checkpoint success and move to the next file; (4) if it differs, regenerate from raw bytes and retry once; (5) an explicit error or missing SHA also gets one corrected retry; (6) if retry fails or still mismatches, checkpoint that file as blocked and keep processing the remaining required files. After the loop, commit only a complete required set of matching blob SHAs. If any required file remains blocked, preserve all matching successful blob IDs and local deliverables, finish every other safe stage, and withhold the nonce. Do not turn one file's failure or uncertainty into a run-wide stop.

Do not stop before attempting
required HTML or evidence uploads based on an anticipated transfer problem;
report a concrete GitHub response only after making the call. Screenshot
retention is best-effort:

Do not stop based on an anticipated transfer problem: make the required calls
and report their actual responses. If a required call errors or returns no
blob SHA, correct the request and retry once. If an actual error persists,
include the operation and exact error, preserve completed work, and resume the
missing publication stage under a valid lock. Send the public nonce only after
both private commits succeed. Do not change job completion or handoff state.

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
