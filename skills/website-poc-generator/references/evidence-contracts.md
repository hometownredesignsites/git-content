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
- Candidate-specific viewport and contact screenshots when available.
- `evidence/run-state.json` as a resumable local checkpoint.

The checkpoint records the current `job_id`, `lock_id`, local output path,
phase, candidate hashes, and completed checks. A continuation can reuse it only
if those job and lock IDs still match the live private inbox and
`current-todo/in-progress.json`. A new chat without the same local checkpoint
starts fresh and does not assume ownership of an existing lock.

For queue work, publish the HTML candidates first to the assigned private
results path:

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
those bytes as base64 in the runtime, and pass the value to `create_blob` with
`encoding: base64`. Do not print encoded payloads in chat. Confirm returned
Git blob IDs, committed tree entries, byte sizes, and the successful
non-forced update to the existing ref. Publish candidates first, evidence
second, then the public random nonce. An incomplete or uncertain private
publication means withhold the nonce and preserve the exact checkpoint.

## `native-qa.json`

Record `schema_version`, `run_id`, `created_at`, `source_url`,
`runtime_profile: "chatgpt_native"`, `native_qa_status`, and the exact
`job_id` and current `lock_id` for queue work. Include one result for each
template with final filename, byte count, SHA-256, static checks, browser and
version when available, desktop/tablet/mobile results, interactions,
screenshots, failures, and repairs. Record Python, Playwright, Chromium,
rendering, byte-integrity, and screenshot capabilities actually used.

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
