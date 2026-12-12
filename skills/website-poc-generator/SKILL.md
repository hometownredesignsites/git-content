---
name: website-poc-generator
description: Generate three source-grounded standalone HTML website proof-of-concept pages for a small business and assess them with static checks and browser QA available in the active ChatGPT session.
---

# Website POC Generator

## Refresh instructions before queue work

At the start of every queued production invocation, before reading the inbox,
checking or acquiring a lock, creating a run directory, researching, or
generating anything, fetch the current branch-head copies of these files from
`hometownredesignsites/git-content`, branch `chatgpt-worker`:

- `skills/website-poc-generator/SKILL.md` (this skill)
- `chatgpt_worker/STAGGERED_DAILY_WORKER_TASK.md` (worker entrypoint)
- `chatgpt_worker/GENERATION_WORKER_CONTRACT.md`

Follow the fetched files instead of cached skill text, an installed older
copy, or saved task instructions that disagree with them. Read any linked
reference needed for the current phase from that same branch. Record the
branch and fetched commit SHA in the run checkpoint when the read route
exposes it. If files were fetched successfully but the route omits the commit
SHA, record that metadata limitation and the fetched blob SHAs; it does not
invalidate the instructions or block production. This per-run refresh
means skill changes take effect on the next worker invocation without sending
each account a separate update message. If none of the available GitHub read
routes can fetch the current files, do not begin production work or modify
queue state; report the exact failed read so the instructions can be refreshed.

## Invocation intent

Classify the current invocation before acting:

- **Scheduled production invocation:** When this skill is invoked by the user's
  enabled recurring `Website POC Worker` task, that scheduled invocation is
  authorization to process one live assigned job under this skill. Refresh
  instructions, inspect the current inbox and job, complete the required
  preflight and publication-capability check, acquire or resume the matching
  lock, and continue through the worker workflow. Do not stop after reporting
  that a job exists, and do not treat a previous message saying “no worker run
  launched” as a prohibition on this separate scheduled invocation.
- **Explicit run request:** A direct user request to run or resume the worker is
  authorization to process one live assigned job under this skill, subject to
  all preflight, lock, QA, and publication gates.
- **Queue lookup or task editing:** A user asking only whether a job exists,
  or asking to edit the recurring task's instructions or schedule, does not by
  itself start production work. For a queue lookup, report live state only. For
  task editing, change only the task configuration requested and do not read or
  mutate production queue state unless separately requested.

These boundaries apply to the current request, not to later scheduled
invocations. A previous queue lookup or task-editing response does not cancel
the enabled worker task. Conversely, the recurring task's authorization never
allows claiming a different job, bypassing a safety gate, or changing queue
completion or handoff state.

## Goal
Given an existing business website URL, create exactly three independent files:
- `candidate-forty.html`
- `candidate-landed.html`
- `candidate-story.html`

Each file is a complete HTML5 document with all CSS in one embedded `<style>` element. Keep this standalone output format; do not emit HTML/CSS chunks, separate stylesheets, build steps, or shared runtime dependencies. Standalone packaging must meet the source, design, evidence, asset, and ChatGPT-native QA requirements below.

## Inputs
Required: existing business website URL. If absent, ask only for the URL before proceeding.

Optional: business name when unclear; additional source URLs or user facts; output directory or naming preference. Reuse facts already provided in the conversation; do not ask the user to repeat them.

For a queue-worker invocation, after refreshing the instructions above, read the current private assignment and acquire the one global `current-todo/in-progress.json` lock before production work. Set `worker_id` to a freshly generated UUID for the invocation acquiring the lock; it is not a stable runtime or account identifier. Store account display name/email separately and use `null` when unavailable. Use a separate UUID for `lock_id`. Preserve the same job and lock IDs throughout the run. If a lock for the same still-assigned job has expired, any worker may reclaim it by replacing it atomically with fresh invocation and lock UUIDs; see [the lock protocol](references/worker-lock-protocol.md). After the minimum pre-upload gate, publish the three exact HTML files first so a later interruption does not lose them, then complete native QA and publish evidence. Checkpoint each completed phase locally so a transient tool or runtime interruption resumes at the first incomplete phase. A standalone skill run without queue context may omit queue identifiers.

## Workflow

Use the following compact sequence. Open linked references at the phase where they apply; do not load every detailed reference before preflight.

### 0. Preflight and execution profile

This is the run state machine: **refresh instructions → confirm assignment → preflight and verify the GitHub upload tool → acquire/resume lock → minimum candidate gate → attempt all candidate blob uploads → full QA → publish evidence → nonce**. Do not skip or reorder a gate.

In queue mode, after confirming the assigned job but **before acquiring or replacing the global lock**, perform a fresh output/Python preflight and inspect the actual GitHub tool schema. The publication route is `READY` only if the available `create_blob` action accepts base64 `content`. If the action or field is absent, record the observed schema and stop before acquiring a new lock or generating production candidates. If the route is available, do not seek a separate file bridge: Python reads the saved file and its returned base64 string is the GitHub call argument.

After the minimum candidate gate, process each candidate through `READ_VERIFIED → PAYLOAD_RETURNED → BLOB_CALL_ISSUED → SHA_MATCHED` using [the evidence contract](references/evidence-contracts.md). **When a complete payload is returned, the next operation must be the actual `create_blob` call with that exact string as `content` and `encoding: base64`.** Do not do more QA, package files, write a status report, or end the run between payload return and the call. Record the actual response before proceeding to the next file. Complete the one corrected retry for any mismatch, error, or missing SHA before classifying that file `BLOCKED`. Resolve each of the three candidate files to `SHA_MATCHED` or an evidence-backed `BLOCKED` state before moving to full QA. Never call an unissued operation a GitHub rejection. A missing path argument, separate runtimes, payload-as-string handoff, or a truncated preview is not evidence that the call is unavailable. Do not make synthetic repository writes. `PUBLICATION_TOOL_UNAVAILABLE` is allowed only when the actual schema lacks the required field or an actual output/call demonstrates a concrete payload limit; record that evidence. If resuming a held lock, preserve safe work and continue while the lock authorizes writes.

Do not infer this invocation's capabilities from a prior worker's failure. If a momentary rate limit prevents the output preflight cell from running, continue read-only assignment checks and source research while respecting its retry interval, then rerun a fresh minimal output-canary cell up to the three-attempt limit in the runtime matrix. Do not acquire/replace a lock, generate candidates, or write production state until required preflight checks pass. If the service explicitly reports an account-quota reset window, do not retry during that window or acquire a lock; leave the assignment available for the normal scheduled workflow. Before source research, create a fresh writable output directory and perform one marker write/read/delete. Check Python, Playwright, and worker-installed native Chromium once using the explicit executable-path procedure in the runtime matrix; never launch Playwright's managed browser. In queue mode, follow [the single-lock workflow](references/worker-lock-protocol.md). For exact-byte upload, retries, and response handling, follow [the evidence contract](references/evidence-contracts.md); for handoff failures and same-run recovery, follow [the runtime matrix](references/chatgpt-runtime-capability-matrix.md). Perform only the in-session QA in [QA requirements](references/qa-requirements.md), using short, phase-specific Python cells. Validate QA code; distinguish harness errors from candidate failures; checkpoint results per candidate and viewport; and rerun affected checks against exact saved bytes after corrections. Do not fetch GitHub runner chunks, transfer repository scripts into Python Run, invoke workflow validators, or attempt the official 27-check suite. Test exact saved bytes at 1440×900 and 390×844; also measure contact layout at 768×900. Tie every result and screenshot to its SHA-256. When a contact form exists, capture and inspect focused desktop and mobile contact screenshots. If QA capability is unavailable while storage is available, continue safe generation and report only dependent checks as BLOCKED.

For a queue-worker invocation, read the live private `current-todo/assignment.json` and process only that assigned customer. Acquire the single global `current-todo/in-progress.json` lock with a fresh UUID and a non-forced update to the existing private branch. The lock records the customer name and worker account display name/email when available. The same account may resume its own unexpired lock with the exact existing `lock_id`; do not rewrite a live lock or overlap another invocation in that account. If the lock is expired and still names the same assigned job, any account may atomically replace it with a fresh UUID lock using a non-forced update. If the update conflicts, reread the assignment and lock: stand down if a different unexpired lock won; if the same expired lock remains on the same assigned job, rebuild the replacement commit from the latest branch head and retry with a fresh lock ID. Never replay a stale commit, reuse or manually delete an expired lock. The lock expires 90 minutes after it starts; there is no renewal. This is a hard processing limit, and a worker must stop publishing once its lock is no longer current. The public dispatcher leaves expired locks and assignments in place; worker reclaim does not depend on dispatcher cleanup. The verifier owns successful completion and lock removal. Never claim another job, clear or extend a lock, inspect downstream Action runs, or update completion state.

If a production attempt is resumed in a different chat/account/runtime, do not require access to the previous runtime's local directory. Follow the staged production-recovery rule in the runtime capability matrix. Candidate files present without an evidence manifest or signal are a provisional checkpoint: fetch and rehash them, then finish full QA on those exact bytes; apply and upload a correction only while evidence and signal are still absent. Once full QA passes, freeze the candidate bytes and publish matching evidence. If full QA and evidence are already published but the signal is absent, verify their exact digests and send only the signal. If local work is unavailable and no reusable candidate checkpoint exists, use a verified attached package or start a fresh local run only after rereading the live assignment and successfully resuming or acquiring its lock under the lock protocol. Do not require confirmation that a previous process has stopped before reclaiming an expired lock: successful replacement fences the old lock, and the old invocation must stop publishing. Never reuse an old local path or hash, modify the assignment, or select a different job.

Image prefetch is not a prerequisite for generation or native QA. For Wix, preserve the discovered rendition URL in evidence and canonicalize its observed `/media/<asset-id>/v1/...` path to `/media/<asset-id>` in production HTML; never embed image bytes. Do not repeat known Wix retrieval probes for this runtime profile. Keep image-content status UNVERIFIED when pixels are unavailable, but do not let this block static, layout, geometry, contrast, or interaction QA. Screenshots with missing images are layout-only and cannot support claims about image relevance, crop, resolution, or alt accuracy. Never request credentials, submit a business form, or change the source site.

### Access failures: recover and continue

Do not treat a blocked website, unavailable Web Search tool, or failed remote-image load as an automatic stop for the run. Follow the bounded fallback in [source research and contact rules](references/source-research.md), record which routes were actually tried, and use only facts supported by the assignment or captured sources. Omit unknown services, locations, contact details, claims, and form fields; never fill gaps with guesses. A source URL or category fallback already allowed by the image policy remains usable when this runtime cannot fetch it; do not require `naturalWidth > 0`, pixel inspection, or a license check before generating. Image bytes, pixels, relevance, and resolution are informational and may remain UNVERIFIED; they do not block candidate generation or native QA. If an image is unavailable, classify screenshots as layout-only and continue all checks that do not depend on image pixels.

Distinguish **continue-work limitations** from **hard stops**. An optional source or image route failing means record the limitation and continue. A transient Python/tool-service error uses the bounded recovery in the runtime matrix; do not abandon completed work or rerun the same failed request unchanged. A changed assignment, competing unexpired lock, or unavailable output storage blocks production writes. If verified inputs are too limited to write truthful business content, do not upload candidates. A provisional private candidate checkpoint is allowed only after the minimum pre-upload gate below; it is not QA approval, release, or completion. If full QA is unavailable or remains incomplete, leave `native_qa_status` accurate and withhold the evidence package and public nonce. Never signal or complete a job unless the current assignment is valid and full `native_qa_status` is `PASS`.

### A failed step does not end the run

### Post-lock progress gate

In queue mode, once the fresh output preflight passes and this invocation owns
or validly resumes the lock for the live assignment, the worker must enter a
production run and make forward progress. Loss of a previous runtime's local
directory, missing candidate files, or absence of a saved checkpoint is a
recovery branch, not a stop condition. Set `recovery_mode` to `RESUME` only
when exact prior artifacts are accessible and rehashed; otherwise set it to
`FRESH`, create a new run ID and output directory, and generate candidates
from the current verified business facts under the same job and lock. Do not
reuse old paths, hashes, or QA results.

Before returning a terminal `PARTIAL` or `BLOCKED` report, the worker must
either have attempted candidate generation or record one of these concrete
stop codes with the observed evidence and last successful phase:
`ASSIGNMENT_CHANGED`, `LOCK_LOST_OR_EXPIRED`, `OUTPUT_STORAGE_FAILED`,
`EXPLICIT_SERVICE_QUOTA`, `INSUFFICIENT_VERIFIED_FACTS`, or
`PERSISTENT_RUNTIME_FAILURE`, or `PUBLICATION_TOOL_UNAVAILABLE`. The last code
is permitted only when the current tool inventory/schema was inspected and
neither a `create_blob` content field nor an already-authorized file-backed
bridge exists; it must never stand in for an unattempted call when a supported
route exists. A quota code requires an actual service quota or reset message.
A persistent runtime failure requires the bounded recovery in the runtime
matrix to have been used. `NO_PRIOR_ARTIFACTS` is not a stop code; it requires
`recovery_mode: FRESH`.

Record `publication_capability`, `recovery_mode`,
`candidate_generation_status`, `first_candidate_saved`, and `stop_code` in the
run checkpoint. If preflight passed, the lock is still current, a supported
publication route is available, and `candidate_generation_status` is
`NOT_RUN`, the finalization gate fails: continue the fresh run instead of
returning a terminal status. Once generation has been attempted, finish all
independent candidate, QA, evidence, and publication work allowed by the
current capabilities and lock. A terminal report with required files marked
`NOT ATTEMPTED` fails its publication gate whenever the schema has `content`,
the complete payload was returned, and the lock still authorizes writes; issue
the actual blob calls first. A generic claim that no file bridge is available
does not satisfy the gate. Never bypass truthfulness, QA, lock, quota, or
publication requirements to satisfy this progress gate.

Treat the workflow as independently checkpointed phases, not one all-or-nothing attempt. For each operational failure, follow that step's bounded retry rule. If the corrected retry also fails, mark only that step `BLOCKED`, preserve the exact tool response and artifacts already completed, and continue every remaining safe, independent task. A blocked status must be backed by an observed failure: record the operation and tool, whether a call was made, the exact response or exception, attempt count, expected/returned identifiers when applicable, last successful checkpoint, and next safe action. If the call could not be formed or invoked, mark it `NOT ATTEMPTED` only with the exact observed interface response or capability evidence; a missing shared path is not enough when `content` is available. Do not describe an unissued call as a GitHub rejection. Generic statements such as “transfer failed,” “tool unavailable,” or “could not publish” are not sufficient. Do not return a generic “blocked” report while QA, evidence preparation, candidate delivery, or other authorized work remains possible.

For every required candidate or evidence blob, use this two-attempt state machine: `READY -> FIRST_CALL -> MATCHED` or `MISMATCH/ERROR -> REBUILT_PAYLOAD -> RETRY_CALL -> MATCHED` or `BLOCKED`. A first mismatch, error, or missing SHA is **not** a terminal result: immediately regenerate base64 from the authoritative saved raw file, recompute the expected Git blob SHA from those bytes, confirm its byte count and SHA-256 are unchanged, then issue exactly one corrected retry. Do not require a separate byte-by-byte comparison against a remote text representation. The returned Git blob SHA matching the locally computed expected Git blob SHA is the authoritative end-to-end check that GitHub received the intended bytes. Record each call's exact response and expected/returned SHA before proceeding. If the retry also fails, mark only that file `BLOCKED`; continue every other required-file upload and all safe independent QA/evidence work. Do not add a mismatched blob to a tree or commit a tree missing a required file. If the lock stops authorizing writes before retry, stop GitHub writes and record `RETRY_DEFERRED_LOCK_LOST`. Before a terminal report, check that no required-file ledger entry remains `MISMATCH`, `ERROR`, `RETRY_PENDING`, or `NOT_ATTEMPTED` when a supported route and valid lock remain available.

- If the provisional candidate upload still fails after its corrected retry, continue full static and available Chromium QA against the frozen local HTML bytes. Finish the per-candidate results, build and save the complete evidence package locally, and provide links to every saved HTML/evidence file. Do not claim the candidate ref was published.
- If native QA passes, attempt the required evidence publication even when candidate publication is still pending, provided the current assignment and lock still authorize writes and the evidence exactly describes the frozen candidate bytes. Record each branch update separately. This permits recovery of either missing publication stage; a later continuation must publish/confirm the candidate set before signaling.
- If evidence publication fails after its retry, do not abandon candidate publication or discard QA. Finish every remaining candidate/evidence operation that can still be completed safely, retain the full evidence package locally, and report the missing stage precisely.
- If a QA unit fails or its harness remains unavailable after the bounded recovery, finish all other candidates and independent QA units. Deliver the HTML and accurate partial QA/evidence locally; do not label incomplete QA `PASS`, publish a passing evidence manifest, or send the nonce.
- If a lock expires, changes, or is replaced, stop production GitHub writes immediately. Continue only local checks, packaging, and reporting on already-created files when the output directory remains available; do not acquire another customer's job or use an obsolete lock.
- A required safety gate is not skippable: before the output canary passes, on an explicit account-quota/reset message, without the current assigned job and owned lock, or when source facts cannot support truthful content, do not generate or write production artifacts. Continue allowed read-only work and deliver the resulting status/research; do not bypass the gate with another worker or executor.

The final response must include links to all deliverables that were actually saved, a per-phase status (`PASS`, `PARTIAL`, `BLOCKED`, or `NOT RUN`), and the exact operation/error for any incomplete step. “Partial” is a valid delivery; silently stopping is not. Never claim a remote upload, evidence validation, or completion that did not occur. Send the nonce only after both required private ref updates succeed and full native QA is `PASS`.

The skill lifecycle is 3 initial slot attempts plus at most 3 targeted retries, one per failed slot.

### 1. Establish verified business inputs

Follow [source research and contact rules](references/source-research.md) and [image policy](references/image-policy.md). Inventory source image references with discovered and canonical URLs, alt text, source page/section, and any dimensions encoded in a CDN rendition. Use canonical Wix original URLs in candidate HTML; do not embed image bytes. Image metadata can guide placement but does not verify unseen pixels. Preserve fact-level provenance and form fields, and never invent claims. Remote image retrieval, pixel review, image-relevance review, source resolution, and reuse-term verification are outside this skill's native QA; report them as UNVERIFIED without probing the known Wix limitation or asking for an external handoff.

### 2. Assign design directions and generate

Create exactly one candidate per fixed slot in order: Forty, Landed, Story. Read [template specifications](references/template-specifications.md) and [candidate design/generation guidance](references/design-system.md). Preserve each template's signature, use complete bundled assets as references, and do not carry demo filler into business output.

### Mobile navigation control

Every candidate with responsive navigation must use one real `<button type="button">` menu control with a valid `aria-controls` reference to the mobile `<nav>`, `aria-expanded="false"` initially, and an accessible name such as `aria-label="Open navigation"`. Its three visible hamburger bars must be three direct child spans, each marked `aria-hidden="true"`; use this structure because the in-session Chromium check locates and measures exactly those three spans:

```html
<button type="button" class="menu-toggle" aria-controls="primary-menu"
        aria-expanded="false" aria-label="Open navigation">
  <span aria-hidden="true"></span>
  <span aria-hidden="true"></span>
  <span aria-hidden="true"></span>
</button>
```

The click handler must keep `aria-expanded` and mobile-nav visibility in sync, open on Enter/Space, close on Escape, and return focus to the menu button after Escape. Give the button a visible `:focus-visible` indicator and make the bars at least 10px wide and 1px high. Do not use two bars, nested bar spans, or CSS pseudo-elements in place of the three measured spans. Run both the static hamburger check and browser interaction checks on the exact final HTML.

### CTA contrast and hero coverage

Treat both requirements as hard, blocking rules on the exact final HTML at desktop and mobile viewports:

- Every visible CTA must have measured text contrast of at least **4.5:1** against its rendered background. This includes the **Contact** CTA in the header/navigation, even when it is styled as a nav link rather than a button. On a light surface use dark text; use white text only on a sufficiently dark fill. Do not infer contrast from the assigned palette—use the browser's computed colors and fail when the background cannot be measured reliably.
- The **Landed** `#banner` hero media layer must cover the complete hero rectangle at both desktop and mobile sizes, within the runner's 2 CSS pixel edge tolerance. Size and position the media layer to fill the hero and use an intentional `cover` crop. A partial-width image or uncovered band fails. Rerun the geometry check after any repair.

### Contact-form controls

Mirror the source contact behavior from captured evidence. When a source form and its field schema are captured, preserve every identifiable non-upload field in order. If form presence is confirmed but its schema remains unavailable after one alternate read-only capture route, preserve any identifiable fields; if none are identifiable, omit the form and inquiry fields, use verified contact actions, and record the source-fidelity limitation without claiming full form parity. Do not invent controls. This alone does not block candidate generation, the provisional checkpoint, or otherwise passing executable native QA. **No candidate may offer file upload in any form.** Never include a file picker (`<input type="file">`), upload/attachment button, drop zone, or upload label; remove both the source file input and its associated visible label/control. Record each omitted source upload in candidate evidence (`reason: "POLICY_NO_FILE_UPLOAD"`, with source position and evidence locator); exclude it from required field parity and set `exact_full_form_parity: false` when any source control is excluded. Keep any reproduced form's no-op CTA and “nothing is sent or stored” disclosure. The blocking static check `no_file_upload_controls` must fail for any file input or remaining upload/attachment option or label anywhere in the candidate.

### 3. Minimum pre-upload QA and candidate checkpoint

Before the full browser QA, save and reread all three candidate HTML files, then pass this exact-byte minimum pre-upload gate. **Do not publish a provisional checkpoint unless every item passes.**

- The files are exactly `candidate-forty.html`, `candidate-landed.html`, and `candidate-story.html`; each is a complete standalone HTML document.
- Compute byte count and SHA-256 for each saved file. The three SHA-256 values must be pairwise distinct. If any two match, treat this as a generation error and correct the affected candidate before upload.
- Verify each file against its assigned template's structural signature in [template specifications](references/template-specifications.md): Forty uses the image-tile layout; Landed uses the alternating spotlight layout; Story uses the divided editorial panels and gallery/items layout. Check the required markers and layout-specific sections, not just the filename, title, or a shared generic page shell. Reject a candidate that has another slot's signature or only superficial slot-specific wording.
- Verify all nine CSS root palette tokens against that slot's exact palette in the template specifications, and confirm the required palette tokens are used in the stylesheet. A shared palette across slots or any wrong token value fails the gate.
- Verify each candidate contains the required HTML5 UP attribution/license comments in both the HTML and embedded CSS source, with the correct template name, official URL, CC BY 3.0 license reference, and modification notice. The attribution must remain comments, not visible page copy.
- Confirm there are no template placeholders/demo copy, unsupported business claims, or invented contact details; CSS and JavaScript are inline with no required external stylesheet, script, build step, sibling asset, or unresolved local file reference; policy-approved source image URLs may remain remote; no file-upload or attachment control exists; and every form is inert with the required no-send disclosure.

Correct any failed item and rerun the entire gate against the exact saved bytes. Record each candidate's byte count, SHA-256, assigned signature, palette result, attribution result, and gate status in the run checkpoint. Only after all three pass may the worker publish them as the provisional checkpoint. This gate is intentionally stricter than basic HTML rendering: a browser rendering successfully does not establish that the three required designs are distinct or correctly assigned.

For queue work, **immediately after the minimum pre-upload gate, make the required `create_blob` calls for all three HTML files**, one at a time, before beginning full browser QA: `results/<result_slug>/run-<job-id>-lock-<lock-id>/`. Resolve each file to `SHA_MATCHED` or `BLOCKED` using the one corrected retry rule; one blocked file does not stop calls for the others. If all three match, attempt the provisional candidate tree, commit, and non-forced ref update. Whether blob or ref publication succeeds or fails, continue full QA and evidence preparation while the current lock authorizes the work. If any blob remains blocked, do not build an incomplete candidate tree; record the precise observed blocker. A local-only candidate set may be delivered as `PARTIAL`, but it is not a completed or verifier-ready production run.

### 4. Full native QA, review, and repair

Apply [QA requirements](references/qa-requirements.md) to each candidate and exact final bytes. Run checks in bounded units—one candidate and one viewport/check group per Python cell where practical—and save the result and checkpoint immediately after each unit. A failure or timeout for one candidate/viewport must not erase previously saved results. Record whether it was a candidate check failure, harness error, or interrupted tool call, with the candidate digest and viewport. Repair every safe, independently verifiable native QA failure before packaging, even when image pixels are unavailable. A request to preserve candidate HTML means keep its verified content and design intact; it does not prohibit a narrow repair that QA proves necessary. Do not stop or ask for permission merely because a repair changes bytes. Apply only bounded repairs and slot-specific retries as defined in [recovery procedures](references/recovery-procedures.md). Record the before/after digest, update the provisional candidate publication under the current lock, and rerun all required static and browser checks for changed bytes. Update the evidence and manifest to match the repaired final candidates before signaling.

Run only the native static and Chromium checks in [QA requirements](references/qa-requirements.md), against the exact final candidate bytes. Do not retrieve or execute the official workflow runner or produce a separate image-review request. Use canonical Wix original URLs in production HTML and retain discovered renditions as provenance. Do not replace unavailable remote images with unrelated or guessed assets. If they do not load, mark remote images as unavailable under the known runtime limitation and classify screenshots as layout-only; continue geometry, contrast, navigation, interaction, and static checks. If the harness throws, capture its exception type, message, traceback, candidate digest, viewport, check group, and last successful checkpoint. Correct and smoke-test the harness before one bounded rerun of the affected checks; never label a harness exception as a candidate failure or PASS, and never replay the same failing cell unchanged.

### 5. Package evidence and decide completion

Publish one composite `native-qa.json` and its separate `manifest.json`. Keep the verifier-required QA fields at the top level; include `source_summary`, `repair_history`, and `run_state_snapshot` sections in that same JSON. Keep mutable `run-state.json` and readable `index.md` local-only, and do not create or upload separate `repairs.json`, `run-state.json`, or `index.md` evidence blobs. The manifest lists only `native-qa.json` and is uploaded as the second required blob. Use the same per-file upload gate for both. A ZIP or file-preparation tool is optional and must never gate publication. A generic analysis-service error is not an upload result: follow the bounded same-invocation recovery in [the runtime matrix](references/chatgpt-runtime-capability-matrix.md), and do not wait for a new user request. Respect explicit quota/reset restrictions; never bypass them by switching tools, executors, or workers.

Follow [the ChatGPT-native deliverable and evidence contract](references/evidence-contracts.md). Run the in-session static checks and available Chromium checks from [QA requirements](references/qa-requirements.md); do not run repository validators. Report one `native_qa_status` for the actual ChatGPT QA scope, plus the informational `image_content_status`. `native_qa_status: PASS` means the exact final files passed every required static and executable browser check in this skill; it does not claim image pixels were reviewed. If browser capability is unavailable, deliver the candidates with `native_qa_status: PARTIAL` when static checks pass and rendered checks are blocked. Use `BLOCKED` only when exact candidate bytes or basic QA execution are unavailable; use `FAIL` for an executed required check that remains failed.

### 6. Save and report

Save the three standalone HTML candidates and required evidence in the run
output directory. Preserve the live assignment's job ID and lock ID in
evidence. Never select or claim a different job. Acquire and retain the single
global lock described in the worker lock reference.

After full native QA passes, freeze the candidate files and **publish the
complete required evidence package** and its seven-day manifest as one commit
to the existing private `temp` branch under
`evidence/<job-id>/lock-<lock-id>/`. Keep all verifier-required QA results
inline in `native-qa.json`; do not split them into sidecars. For each required
candidate or evidence file, compute the local byte count and SHA-256 needed by
the QA report or manifest, compute the expected Git blob SHA from those same
raw bytes, base64-encode the bytes, and pass that value to GitHub
`create_blob` with `encoding: base64`. Add the returned blob SHA to a tree only
when it matches the expected Git blob SHA. The public verifier independently
checks the committed candidate and evidence bytes against the QA and manifest
SHA-256 hashes. Build commits on the existing refs and update with `force: false`.
Required evidence publication is mandatory; do not end the run with required
evidence only on local storage or with only the HTML checkpoint published.
Create one blob per required evidence file, passing its complete
runtime-generated base64 payload directly to the GitHub call. Require
successful responses from all required blob, tree, commit, and ref-update
calls. Retry each failed or incomplete required-file write once with a corrected
payload/request under the two-attempt state machine above. A
presumed payload-size, encoding, transcription, or tool limitation is not a
substitute for making the required call. If a real GitHub error persists,
preserve the successful writes and exact error, then resume the missing
evidence publication under a currently valid lock; do not send the nonce.
If a ref update conflicts or times out ambiguously,
reread the ref to
determine whether it succeeded or to rebuild on the latest head. Do not
display base64 in chat.

Do not stop based on an anticipated transfer problem: make the required calls
and report their actual responses. If a required call errors or returns no
blob SHA, correct the request and retry once. If an actual error persists,
include the operation and exact error, preserve completed work, and resume the
missing publication stage under a valid lock. Send the public nonce only after
both private commits succeed. Do not change job completion or handoff state.

Screenshot retention is optional best-effort and is not a publication gate.
Capture and inspect screenshots locally for QA. After preparing the required
candidate and evidence files, make at most one `create_blob` attempt per
optional screenshot, passing its runtime-generated base64 string unchanged as
the tool argument. Required candidate and evidence files follow the two-attempt
retry rule; optional screenshots are never retried. Add a screenshot blob
to the evidence tree only when that call returns successfully. Store uploaded
copies under `evidence/<job-id>/lock-<lock-id>/optional-screenshots/` and do
not list them in `manifest.json`; the verifier checks required manifest files
and ignores optional screenshot copies, while weekly retention removes the
entire lock folder. If a screenshot cannot be passed or its upload call fails,
mark it `local_only` in `native-qa.json` and `index.md`, omit it from the tree,
and continue without retrying. Screenshot upload failure, omission, or delay
must never hold the required evidence commit or public nonce.
If the candidate checkpoint succeeds but full QA, evidence publication, or a
tool call is interrupted, preserve the private candidates and do not send a
signal. A later continuation fetches and rehashes those files, completes QA,
and publishes the matching evidence. If a QA correction is necessary while no
evidence commit or signal exists, update the provisional candidate checkpoint
and rerun all affected checks. Once evidence is committed, do not change the
candidate files without rebuilding and verifying the matching evidence before
signaling. This staged recovery is not a reason to discard or regenerate valid
candidates. Update only `signal.json` on the public
`worker-evidence-ready` branch with a new random nonce after both private
stages have succeeded. Do not include customer, job, worker, candidate, or
evidence details in the public signal.
In `manifest.json`, every `files[].path` must be repository-root-relative and
start with `evidence/<job-id>/lock-<lock-id>/`; do not use paths relative only
to the evidence directory. Do not include `manifest.json` in its own file list.
Build trees from returned blob SHAs that match the locally computed expected
Git blob SHAs, commit on the existing branch head, and update refs with
`force: false`. If a ref update
conflicts, reread the ref and rebuild on the latest head; make one corrected
non-forced retry. On a timeout or uncertain ref result, reread the ref to see
whether the write succeeded before retrying. For an explicit failed required-file
upload, missing blob SHA, or returned-SHA mismatch, immediately regenerate and
verify the payload from the exact saved bytes, then retry that file once. Do not
stop or return a partial report while that retry remains pending. Preserve
matching successful writes and exact failure details while recovering. Send the
nonce once both complete private ref
updates return success;
the public verifier checks actual file bytes, manifest hashes, and candidate
QA before it completes the job. Do not perform duplicate remote readback or
inspect the Action run.

The upload is the end of the worker's publication step. Do not read back the
remote files, inspect GitHub Action runs, or update queue completion state. The
public GitHub Actions verify the uploaded candidate and evidence bytes, mark
the job complete, and advance the current-todo assignment. Report local QA
results, uploaded paths, and whether each upload operation succeeded. If an
upload fails, report the failure without claiming completion.
## Completion gate

The task is complete for this skill when all three named files exist, are independent standalone HTML documents, and pass the ChatGPT-native static and available desktop, tablet contact-layout, and mobile Chromium checks against their exact final digests. Any post-QA edit invalidates affected results until rerun. Missing image pixels do not block this result; record `image_content_status: UNVERIFIED` and do not claim image approval. If browser QA is unavailable, deliver the files with a `PARTIAL` result and identify the unavailable checks. Do not report or imply workflow/official-suite QA.

## Safe output rule

Standalone runs create local POC files only unless the user separately requests a repository write. A queue-worker invocation is authorized to publish only to the private results and evidence paths assigned to its current job and live `lock_id`, using the scheduled worker's GitHub integration. This publication stores candidate artifacts; it does not deploy or overwrite a business website.
## Queue ownership

Use the single global lock procedure in
[`worker-lock-protocol.md`](references/worker-lock-protocol.md). Store its
`lock_id` in the local run checkpoint and preserve it through retries and
continuations. Workers may replace an expired lock for the same current
assignment with a fresh UUID through the atomic lock update; the verifier
removes the current lock after verified completion. Workers never clear or
extend a lock.


Exact-byte upload, retry, and response handling are defined in [the evidence contract](references/evidence-contracts.md); transient handoff recovery is defined in [the runtime matrix](references/chatgpt-runtime-capability-matrix.md). Worker runs must not pause, disable, or reschedule the recurring automation.
