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
last completed phase, each candidate's path/byte count/SHA-256, publication
status, and QA status at candidate-and-viewport granularity. For every check
unit, record its check IDs, candidate digest, viewport (when applicable),
status (`PASS`, `FAIL`, `BLOCKED`, or `INTERRUPTED`), result/evidence paths,
and completion time. For a harness or upload error, also record the error type,
message, relevant traceback or tool response, expected/actual blob IDs where
applicable, and the next recovery action. Keep completed results when a later
unit fails; a checkpoint records progress and never upgrades incomplete work
to PASS. A continuation can reuse it only if those job and lock IDs still
match the live private inbox and `current-todo/in-progress.json`. A new chat
without the same local checkpoint starts fresh and does not assume ownership
of an existing lock.

For queue work, publish the HTML candidates immediately after the minimum
pre-upload gate, before full browser QA, to the assigned private results path:

`results/<result_slug>/run-<job-id>-lock-<lock-id>/`

After full QA, publish evidence to the existing private `temp` branch under:

`evidence/<job-id>/lock-<lock-id>/`

The manifest lists every payload file except itself, using repository-root
relative paths. Each entry includes exact byte count and SHA-256. Include the
job ID and lock ID, `created_at_utc`, and an `expires_at_utc` exactly seven
days later. The weekly public Action prunes expired entries from the existing
`temp` branch. Never create a new evidence branch or put customer data in the
public repository.

Use exact-byte Git Data API publication: read runtime files as bytes, encode
those same bytes as base64 in the runtime, locally decode the payload and
assert it equals the original bytes, then pass it to `create_blob` with
`encoding: base64`. Compute the expected Git blob ID from those raw bytes and
confirm the returned blob ID, committed tree entry, byte sizes, and the
successful non-forced update to the existing ref. If a returned ID mismatches,
do not include it in a tree or advance the ref; record expected/actual IDs,
recompute from the saved file bytes, correct the request, and perform the one
retry before declaring the upload failed. Do not print encoded payloads in
chat. If a screenshot's exact bytes cannot be passed to the GitHub operation
after that retry, do not let the screenshot block publication of the
candidate-matched JSON and text evidence. Keep the screenshot locally, record
its path, digest, and `publication_status: "local_only"` in `native-qa.json`,
and disclose the omission in `index.md`; do not list a missing screenshot in
the GitHub manifest. The verifier checks every manifest-listed file and the
matching passing `native-qa.json`; it does not require screenshot files.
Publish candidates first, complete and checkpoint full QA, publish the
manifest and available evidence second, then send the public random nonce.
Withhold the nonce if any manifest-listed file or candidate publication is
incomplete or uncertain.

## `native-qa.json`

Record `schema_version`, `run_id`, `created_at`, `source_url`,
`runtime_profile: "chatgpt_native"`, `native_qa_status`, and the exact
`job_id` and current `lock_id` for queue work. Include one result for each
template with final filename, byte count, SHA-256, static checks, browser and
version when available, desktop/tablet/mobile results, interactions,
screenshots, failures, and repairs. Record Python, Playwright, Chromium,
rendering, byte-integrity, and screenshot capabilities actually used.

Keep `native-qa.json` compact enough to pass as one GitHub tool argument. Do
not treat a payload's character count alone as a transfer failure. First
minify JSON without dropping fields. If the full report cannot be placed into
one tool call without truncation or unsafe manual relay, proactively split
the detail before uploading; an explicit tool rejection is not required. Keep
`native-qa.json` as the verifier-facing summary with all required identity
fields, `native_qa_status`, each candidate's filename/size/SHA-256, and paths
to detailed reports. Put full per-template check details in
`evidence/qa-forty.json`, `evidence/qa-landed.json`, and
`evidence/qa-story.json`. If any sidecar is also too large to pass safely,
split it by check group into smaller JSON files. Preserve all QA data; do not
drop fields to fit. Include every sidecar in the manifest and publish the
summary and sidecars as separate exact-byte blobs. Do not print base64 or stop
merely because the encoded string is long; make each payload small enough to
transfer, then verify it normally.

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
