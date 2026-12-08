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
branch and fetched commit SHA in the run checkpoint. This per-run refresh
means skill changes take effect on the next worker invocation without sending
each account a separate update message. If none of the available GitHub read
routes can fetch the current files, do not begin production work or modify
queue state; report the exact failed read so the instructions can be refreshed.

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

This skill targets an unattended ChatGPT session. In queue mode, after confirming an assigned job but **before acquiring or replacing the global lock**, perform one fresh current-session writable-output and Python preflight. Do not infer this invocation's capabilities from a prior worker's failure. If the current preflight passes, acquire or resume the lock and continue. If a momentary rate limit prevents the preflight cell from running, continue read-only assignment checks and source research while respecting its retry interval, then rerun a fresh minimal output-canary cell up to the three-attempt limit in the runtime matrix. Do not acquire/replace a lock, generate candidates, or write production state until the canary passes. If the service explicitly reports an account-quota reset window, do not retry during that window or acquire a lock; leave the assignment available for the normal scheduled workflow. Before source research, create a fresh writable output directory and perform one marker write/read/delete. Check Python and available Chromium/Playwright once, then continue with the run. In queue mode, follow [the single-lock workflow](references/worker-lock-protocol.md); no synthetic GitHub upload preflight is required. Use the connected GitHub integration to publish files as base64 Git blobs. For a successful `create_blob` response, use its returned blob SHA in the tree and continue; do not independently calculate a Git blob SHA, compare it with the returned value, or read the remote file back. Record local byte counts and SHA-256 values in QA and the evidence manifest. The public GitHub verifier checks the uploaded bytes against those records and is the single remote-integrity gate. Retry once only when the GitHub write call returns an error or no blob SHA; a difference from a locally computed Git blob ID is not an upload failure. After successful tree, commit, and non-forced ref-update calls, send the nonce. Read back a ref only after a conflict or ambiguous timeout. Never use lossy text writes or display base64 in user-facing chat. Follow the runtime matrix for transient tool-service failures, and do not replay completed work. Perform only the in-session QA defined in [QA requirements](references/qa-requirements.md), using short, phase-specific Python cells written in this session. Validate QA code before trusting results; distinguish harness errors from candidate failures, persist results per candidate and viewport, and rerun affected checks against exact saved bytes after a correction. Do not fetch GitHub runner chunks, transfer repository scripts into Python Run, invoke workflow validators, or attempt the official 27-check suite. Test exact saved bytes at 1440×900 and 390×844; also measure contact layout at 768×900. Tie every result and screenshot to its SHA-256. When a contact form exists, capture and inspect focused desktop and mobile contact screenshots. If QA capability is unavailable while storage is available, continue safe generation and report only dependent checks as BLOCKED.

**File-to-blob rule:** Finalize and save each file before uploading. Read the source file as raw bytes, compute its byte count and SHA-256 from those bytes, then base64-encode those same bytes in the runtime. Strictly decode that generated base64 locally and confirm it equals the original raw bytes. If this local check fails, discard only the encoded payload and regenerate it once from the saved file bytes; never rebuild file contents from report text, a transcript, a preview, or re-serialized JSON. Pass the exact generated base64 as `content` to GitHub `create_blob` with `encoding: base64`; do not transcode, split, trim, append a newline, or manually reconstruct it.

**A returned blob SHA means that file upload succeeded.** Record the exact path-to-SHA mapping in `evidence/run-state.json` immediately, then continue to the next required file. Do not discard or retry a successful result because the tool preview looks shortened, you cannot independently inspect the submitted argument, or a separately reconstructed payload differs. Those observations do not override GitHub's successful response. Do not compute/compare a Git blob ID or read the blob back. A successful upload of one file is not completion of the package: attempt every remaining required file, then create the tree, commit, and non-forced ref update when all required blobs have successful returned SHAs. Retry a file once only after an explicit tool error or a response without a blob SHA. If that corrected retry also fails, record the exact response for that file and continue attempting every other required file and every other safe publication stage. Preserve all successful SHAs. Do not create an incomplete required-evidence tree or send the nonce unless both complete private ref updates succeed. The public verifier checks the committed bytes against local SHA-256 records. Keep base64 out of user-facing chat. Follow the exact transfer procedure in [the evidence contract](references/evidence-contracts.md).

For a queue-worker invocation, read the live private `current-todo/assignment.json` and process only that assigned customer. Acquire the single global `current-todo/in-progress.json` lock with a fresh UUID and a non-forced update to the existing private branch. The lock records the customer name and worker account display name/email when available. The same account may resume its own unexpired lock with the exact existing `lock_id`; do not rewrite a live lock or overlap another invocation in that account. If the lock is expired and still names the same assigned job, any account may atomically replace it with a fresh UUID lock using a non-forced update. If the update conflicts, reread the assignment and lock: stand down if a different unexpired lock won; if the same expired lock remains on the same assigned job, rebuild the replacement commit from the latest branch head and retry with a fresh lock ID. Never replay a stale commit, reuse or manually delete an expired lock. The lock expires 90 minutes after it starts; there is no renewal. This is a hard processing limit, and a worker must stop publishing once its lock is no longer current. The public dispatcher leaves expired locks and assignments in place; worker reclaim does not depend on dispatcher cleanup. The verifier owns successful completion and lock removal. Never claim another job, clear or extend a lock, inspect downstream Action runs, or update completion state.

If a production attempt is resumed in a different chat/account/runtime, do not require access to the previous runtime's local directory. Follow the staged production-recovery rule in the runtime capability matrix. Candidate files present without an evidence manifest or signal are a provisional checkpoint: fetch and rehash them, then finish full QA on those exact bytes; apply and upload a correction only while evidence and signal are still absent. Once full QA passes, freeze the candidate bytes and publish matching evidence. If full QA and evidence are already published but the signal is absent, verify their exact digests and send only the signal. If local work is unavailable and no reusable candidate checkpoint exists, use a verified attached package or start a fresh local run only after rereading the live assignment and successfully resuming or acquiring its lock under the lock protocol. Do not require confirmation that a previous process has stopped before reclaiming an expired lock: successful replacement fences the old lock, and the old invocation must stop publishing. Never reuse an old local path or hash, modify the assignment, or select a different job.

Image prefetch is not a prerequisite for generation or native QA. For Wix, preserve the discovered rendition URL in evidence and canonicalize its observed `/media/<asset-id>/v1/...` path to `/media/<asset-id>` in production HTML; never embed image bytes. Do not repeat known Wix retrieval probes for this runtime profile. Keep image-content status UNVERIFIED when pixels are unavailable, but do not let this block static, layout, geometry, contrast, or interaction QA. Screenshots with missing images are layout-only and cannot support claims about image relevance, crop, resolution, or alt accuracy. Never request credentials, submit a business form, or change the source site.

### Access failures: recover and continue

Do not treat a blocked website, unavailable Web Search tool, or failed remote-image load as an automatic stop for the run. Follow the bounded fallback in [source research and contact rules](references/source-research.md), record which routes were actually tried, and use only facts supported by the assignment or captured sources. Omit unknown services, locations, contact details, claims, and form fields; never fill gaps with guesses. A source URL or category fallback already allowed by the image policy remains usable when this runtime cannot fetch it; do not require `naturalWidth > 0`, pixel inspection, or a license check before generating. Image bytes, pixels, relevance, and resolution are informational and may remain UNVERIFIED; they do not block candidate generation or native QA. If an image is unavailable, classify screenshots as layout-only and continue all checks that do not depend on image pixels.

Distinguish **continue-work limitations** from **hard stops**. An optional source or image route failing means record the limitation and continue. A transient Python/tool-service error uses the bounded recovery in the runtime matrix; do not abandon completed work or rerun the same failed request unchanged. A changed assignment, competing unexpired lock, or unavailable output storage blocks production writes. If verified inputs are too limited to write truthful business content, do not upload candidates. A provisional private candidate checkpoint is allowed only after the minimum pre-upload gate below; it is not QA approval, release, or completion. If full QA is unavailable or remains incomplete, leave `native_qa_status` accurate and withhold the evidence package and public nonce. Never signal or complete a job unless the current assignment is valid and full `native_qa_status` is `PASS`.

### A failed step does not end the run

Treat the workflow as independently checkpointed phases, not one all-or-nothing attempt. For each operational failure, follow that step's bounded retry rule. If the corrected retry also fails, mark only that step `BLOCKED`, preserve the exact tool response and artifacts already completed, and continue every remaining safe, independent task. Do not return a generic “blocked” report while QA, evidence preparation, candidate delivery, or other authorized work remains possible.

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

Mirror whether the source site has a contact form: if the source has none, do not add a form or inquiry fields; if it has one, include a source-grounded form and preserve its identifiable non-upload fields. **No candidate may offer file upload in any form.** Never include a file picker (`<input type="file">`), upload/attachment button, drop zone, or upload label; remove both the source file input and its associated visible label/control. Keep the source-based contact form and all other identifiable non-upload fields. Record each omitted source upload in candidate evidence (`reason: "POLICY_NO_FILE_UPLOAD"`, with source position and evidence locator); exclude it from required field parity and set `exact_full_form_parity: false` when any source control is excluded. Keep the form's no-op CTA and “nothing is sent or stored” disclosure. The blocking static check `no_file_upload_controls` must fail for any file input or remaining upload/attachment option or label anywhere in the candidate.

### 3. Minimum pre-upload QA and candidate checkpoint

Before the full browser QA, save and reread all three candidate HTML files, then pass this exact-byte minimum pre-upload gate. **Do not publish a provisional checkpoint unless every item passes.**

- The files are exactly `candidate-forty.html`, `candidate-landed.html`, and `candidate-story.html`; each is a complete standalone HTML document.
- Compute byte count and SHA-256 for each saved file. The three SHA-256 values must be pairwise distinct. If any two match, treat this as a generation error and correct the affected candidate before upload.
- Verify each file against its assigned template's structural signature in [template specifications](references/template-specifications.md): Forty uses the image-tile layout; Landed uses the alternating spotlight layout; Story uses the divided editorial panels and gallery/items layout. Check the required markers and layout-specific sections, not just the filename, title, or a shared generic page shell. Reject a candidate that has another slot's signature or only superficial slot-specific wording.
- Verify all nine CSS root palette tokens against that slot's exact palette in the template specifications, and confirm the required palette tokens are used in the stylesheet. A shared palette across slots or any wrong token value fails the gate.
- Verify each candidate contains the required HTML5 UP attribution/license comments in both the HTML and embedded CSS source, with the correct template name, official URL, CC BY 3.0 license reference, and modification notice. The attribution must remain comments, not visible page copy.
- Confirm there are no template placeholders/demo copy, unsupported business claims, or invented contact details; CSS and JavaScript are inline with no required external stylesheet, script, build step, sibling asset, or unresolved local file reference; policy-approved source image URLs may remain remote; no file-upload or attachment control exists; and every form is inert with the required no-send disclosure.

Correct any failed item and rerun the entire gate against the exact saved bytes. Record each candidate's byte count, SHA-256, assigned signature, palette result, attribution result, and gate status in the run checkpoint. Only after all three pass may the worker publish them as the provisional checkpoint. This gate is intentionally stricter than basic HTML rendering: a browser rendering successfully does not establish that the three required designs are distinct or correctly assigned.

For queue work, **publish all three HTML files together to the assigned private results path as a required provisional candidate checkpoint immediately after the minimum pre-upload gate, before full browser QA**: `results/<result_slug>/run-<job-id>-lock-<lock-id>/`. This publication is required for a completed production run. Attempt the calls and bounded retry as described; never skip them based on an anticipated limitation. If a corrected retry still fails, mark only the candidate ref stage `BLOCKED`, preserve the exact response, and continue full QA and local evidence preparation on the frozen HTML. Do not defer the first upload attempt until after QA. Create one blob per file, passing the complete runtime-generated base64 directly to the GitHub call. Use each successful `create_blob` response's SHA in the tree; do not recompute or compare Git blob IDs. Require successful create-blob responses for all three files, then successful tree, commit, and non-forced ref-update responses. Do not retry a successful call because its returned SHA differs from a local calculation. Record `candidate_checkpoint: PUBLISHED` only after the ref update succeeds; otherwise record `BLOCKED` with the exact error. A local-only candidate set may be delivered as `PARTIAL`, but it is not a completed or verifier-ready production run. Continue QA and checkpointing while publication is pending.

### 4. Full native QA, review, and repair

Apply [QA requirements](references/qa-requirements.md) to each candidate and exact final bytes. Run checks in bounded units—one candidate and one viewport/check group per Python cell where practical—and save the result and checkpoint immediately after each unit. A failure or timeout for one candidate/viewport must not erase previously saved results. Record whether it was a candidate check failure, harness error, or interrupted tool call, with the candidate digest and viewport. Repair every safe, independently verifiable native QA failure before packaging, even when image pixels are unavailable. Apply only bounded repairs and slot-specific retries as defined in [recovery procedures](references/recovery-procedures.md). A changed HTML file invalidates its prior digest-bound checks; rerun all affected native checks.

Run only the native static and Chromium checks in [QA requirements](references/qa-requirements.md), against the exact final candidate bytes. Do not retrieve or execute the official workflow runner or produce a separate image-review request. Use canonical Wix original URLs in production HTML and retain discovered renditions as provenance. Do not replace unavailable remote images with unrelated or guessed assets. If they do not load, mark remote images as unavailable under the known runtime limitation and classify screenshots as layout-only; continue geometry, contrast, navigation, interaction, and static checks. If the harness throws, capture its exception type, message, traceback, candidate digest, viewport, check group, and last successful checkpoint. Correct and smoke-test the harness before one bounded rerun of the affected checks; never label a harness exception as a candidate failure or PASS, and never replay the same failing cell unchanged.

### 5. Package evidence and decide completion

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
the QA report or manifest, base64-encode its bytes, and pass that value to
GitHub `create_blob` with `encoding: base64`. On success, use the returned blob
SHA in the tree. Do not independently calculate Git blob IDs, compare blob
IDs, or read files back after a successful write; the public verifier checks
the actual committed candidate and evidence bytes against the QA and manifest
hashes. Build commits on the existing refs and update with `force: false`.
Required evidence publication is mandatory; do not end the run with required
evidence only on local storage or with only the HTML checkpoint published.
Create one blob per required evidence file, passing its complete
runtime-generated base64 payload directly to the GitHub call. Require
successful responses from all required blob, tree, commit, and ref-update
calls. Retry a failed or incomplete write once with a corrected request. A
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
screenshot, passing runtime-generated base64 directly as the tool argument;
do not manually transcribe or reconstruct its payload. Add a screenshot blob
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
Build trees from the blob SHAs returned by successful create calls, commit on
the existing branch head, and update refs with `force: false`. If a ref update
conflicts, reread the ref and rebuild on the latest head; make one corrected
non-forced retry. On a timeout or uncertain ref result, reread the ref to see
whether the write succeeded before retrying. For an explicit failed file
upload, correct the request and retry once; do not retry a successful upload
because a locally calculated Git blob SHA differs. Preserve successful writes
while recovering. Send the nonce once both private ref updates return success;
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


### Upload-response decision rule

For every required candidate or evidence file, a `create_blob` response with a blob SHA and no explicit error is a successful upload call. Immediately checkpoint that path and returned SHA, then call `create_blob` for the next required file. Continue until every required file has been attempted; do not stop the batch after the first success or after one file's corrected retry fails. A tool transcript, echoed argument, or visible preview that appears to abbreviate, omit, or truncate base64 does not show what GitHub received and cannot invalidate a successful response. Do not stop, retry, read the blob back, or manually reconstruct a successful payload based only on that display. Retry once only after an explicit GitHub error or a response with no blob SHA. A failed strict-base64 round-trip is actionable only before calling GitHub; it cannot retroactively invalidate a successful GitHub response. Build and commit the complete required set only when every required file has a successful returned SHA; preserve successful writes if another file remains blocked. The public verifier checks the actual committed bytes; let it decide integrity. Worker runs must not pause, disable, or reschedule the recurring automation.
