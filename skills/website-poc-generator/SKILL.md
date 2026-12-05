---
name: website-poc-generator
description: Generate three source-grounded standalone HTML website proof-of-concept pages for a small business and assess them with static checks and browser QA available in the active ChatGPT session.
---

# Website POC Generator

## Goal
Given an existing business website URL, create exactly three independent files:
- `candidate-forty.html`
- `candidate-landed.html`
- `candidate-story.html`

Each file is a complete HTML5 document with all CSS in one embedded `<style>` element. Keep this standalone output format; do not emit HTML/CSS chunks, separate stylesheets, build steps, or shared runtime dependencies. Standalone packaging must meet the source, design, evidence, asset, and ChatGPT-native QA requirements below.

## Inputs
Required: existing business website URL. If absent, ask only for the URL before proceeding.

Optional: business name when unclear; additional source URLs or user facts; output directory or naming preference. Reuse facts already provided in the conversation; do not ask the user to repeat them.

For a queue-worker invocation, read the current private assignment and acquire the one global `current-todo/in-progress.json` lock before production work. The lock has a UUID `lock_id` and fixed expiry; there are no epochs, heartbeats, or per-customer locks. Preserve the same job and lock IDs throughout the run. If a lock for the same still-assigned job has expired, any worker may reclaim it by replacing it atomically with a fresh lock ID; see [the lock protocol](references/worker-lock-protocol.md). After the minimum pre-upload gate, publish the three exact HTML files first so a later interruption does not lose them, then complete native QA and publish evidence. Checkpoint each completed phase locally so a transient tool or runtime interruption resumes at the first incomplete phase. A standalone skill run without queue context may omit queue identifiers.

## Workflow

Use the following compact sequence. Open linked references at the phase where they apply; do not load every detailed reference before preflight.

### 0. Preflight and execution profile

This skill targets an unattended ChatGPT session. Before source research, create a fresh writable output directory and perform one marker write/read/delete. Check Python and available Chromium/Playwright once, then continue with the run. In queue mode, follow [the single-lock workflow](references/worker-lock-protocol.md); no synthetic GitHub upload preflight is required. Use the connected GitHub integration to publish actual files as exact base64 Git blobs and verify their returned blob IDs, committed tree entries, and non-forced ref updates. Before each `create_blob` call, round-trip the generated base64 locally (`base64.b64decode(payload, validate=True) == raw_bytes`) and derive the expected Git blob ID, byte count, SHA-256, and payload from that same saved-byte snapshot. If the returned ID differs, keep the file immutable, record the mismatch and set that file's checkpoint to `retry_pending`; reread the file, rebuild and round-trip the payload, and perform the one allowed corrected retry while the same publication attempt remains authorized. Do not report the mismatch as final until that retry was attempted; if a tool limit interrupts it, preserve `retry_pending` so the next valid continuation resumes at that file. Never switch to lossy text transport or expose base64 in chat. Follow the runtime matrix for transient tool-service failures, and do not replay completed work. Perform only the in-session QA defined in [QA requirements](references/qa-requirements.md), using short, phase-specific Python cells written in this session. Validate QA code before trusting results; distinguish harness errors from candidate failures, persist results per candidate and viewport, and rerun affected checks against exact saved bytes after a correction. Do not fetch GitHub runner chunks, transfer repository scripts into Python Run, invoke workflow validators, or attempt the official 27-check suite. Test exact saved bytes at 1440×900 and 390×844; also measure contact layout at 768×900. Tie every result and screenshot to its SHA-256. When a contact form exists, capture and inspect focused desktop and mobile contact screenshots. If QA capability is unavailable while storage is available, continue safe generation and report only dependent checks as BLOCKED.

**Binary upload clarification:** Base64 passed as the `content` value of `create_blob` with `encoding: base64` is the approved exact-byte upload. Although the API argument is a string, this is not a UTF-8/text-file fallback. Never transcode the file to UTF-8 or display the base64 in user-facing chat. Read the local file bytes, encode them in the runtime, and supply that encoded value only in the GitHub tool call.

For a queue-worker invocation, read the live private `current-todo/assignment.json` and process only that assigned customer. Acquire the single global `current-todo/in-progress.json` lock with a fresh UUID and a non-forced update to the existing private branch. The lock records the customer name and worker account display name/email when available. The same account may resume its own unexpired lock with the exact existing `lock_id`; do not rewrite a live lock or overlap another invocation in that account. If the lock is expired and still names the same assigned job, any account may atomically replace it with a fresh UUID lock using a non-forced update. If the update conflicts, reread the assignment and lock: stand down if a different unexpired lock won; if the same expired lock remains on the same assigned job, rebuild the replacement commit from the latest branch head and retry with a fresh lock ID. Never replay a stale commit, reuse or manually delete an expired lock. The lock expires 90 minutes after it starts; there is no heartbeat or renewal. This is a hard processing limit, and a worker must stop publishing once its lock is no longer current. The public dispatcher leaves expired locks and assignments in place; worker reclaim does not depend on dispatcher cleanup. The verifier owns successful completion and lock removal. Never claim another job, clear or extend a lock, inspect downstream Action runs, or update completion state.

If a production attempt is resumed in a different chat/account/runtime, do not require access to the previous runtime's local directory. Follow the staged production-recovery rule in the runtime capability matrix. Candidate files present without an evidence manifest or signal are a provisional checkpoint: fetch and rehash them, then finish full QA on those exact bytes; apply and upload a correction only while evidence and signal are still absent. Once full QA passes, freeze the candidate bytes and publish matching evidence. If full QA and evidence are already published but the signal is absent, verify their exact digests and send only the signal. If local work is unavailable and no reusable candidate checkpoint exists, use a verified attached package or start a fresh local run under the same live assignment after confirming the prior worker stopped. Never reuse an old local path or hash, and never change or reclaim the live assignment.

Image prefetch is not a prerequisite for generation or native QA. For Wix, preserve the discovered rendition URL in evidence and canonicalize its observed `/media/<asset-id>/v1/...` path to `/media/<asset-id>` in production HTML; never embed image bytes. Do not repeat known Wix retrieval probes for this runtime profile. Keep image-content status UNVERIFIED when pixels are unavailable, but do not let this block static, layout, geometry, contrast, or interaction QA. Screenshots with missing images are layout-only and cannot support claims about image relevance, crop, resolution, or alt accuracy. Never request credentials, submit a business form, or change the source site.

### Access failures: recover and continue

Do not treat a blocked website, unavailable Web Search tool, or failed remote-image load as an automatic stop for the run. Follow the bounded fallback in [source research and contact rules](references/source-research.md), record which routes were actually tried, and use only facts supported by the assignment or captured sources. Omit unknown services, locations, contact details, claims, and form fields; never fill gaps with guesses. A source URL or category fallback already allowed by the image policy remains usable when this runtime cannot fetch it; do not require `naturalWidth > 0`, pixel inspection, or a license check before generating. Image bytes, pixels, relevance, and resolution are informational and may remain UNVERIFIED; they do not block candidate generation or native QA. If an image is unavailable, classify screenshots as layout-only and continue all checks that do not depend on image pixels.

Distinguish **continue-work limitations** from **hard stops**. An optional source or image route failing means record the limitation and continue. A transient Python/tool-service error uses the bounded recovery in the runtime matrix; do not abandon completed work or rerun the same failed request unchanged. A changed assignment, competing unexpired lock, or unavailable output storage blocks repository writes. If verified inputs are too limited to write truthful business content, do not upload candidates. A provisional private candidate checkpoint is allowed only after the minimum pre-upload gate below; it is not QA approval, release, or completion. If full QA is unavailable or remains incomplete, leave `native_qa_status` accurate and withhold the evidence package and public nonce. Never signal or complete a job unless the current assignment is valid and full `native_qa_status` is `PASS`.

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

Before the full browser QA, save and reread all three candidate HTML files. Run the minimum pre-upload gate against their exact bytes: each is a complete standalone HTML document; each has the assigned Forty, Landed, or Story signature; there are no template placeholders/demo copy or unsupported business claims; CSS and JavaScript are inline with no required external stylesheet, script, build step, sibling asset, or unresolved local file reference; policy-approved source image URLs may remain remote; no file upload control exists; and every form is inert with the required no-send disclosure. Correct any failure and repeat this gate. Compute and record each final byte count and SHA-256.

For queue work, publish the three files together to the assigned private results path as a **provisional candidate checkpoint**: `results/<result_slug>/run-<job-id>-lock-<lock-id>/`. Verify each blob identity, tree entry, and non-forced ref update. This private checkpoint is not QA approval or release-ready output; the verifier waits for the complete evidence package and public nonce. Record `candidate_checkpoint: PUBLISHED` and `native_qa_status: PENDING` in the local run-state checkpoint. Before each blob call, verify locally that strict base64 decoding of the outgoing payload reproduces the exact raw bytes used to calculate its expected Git blob ID. If an upload fails or a returned blob ID differs from the locally computed Git blob ID, do not build a tree or advance the ref with the suspect blob. Record the file, attempt number/status, expected and returned IDs, byte count, SHA-256, base64 character count, tool error, and encoding; re-read the saved bytes, rebuild and round-trip the base64, recompute the IDs, and attempt one corrected retry. A mismatch remains `retry_pending` until that retry is actually attempted; if interrupted by a tool/service limit, checkpoint it for continuation rather than reporting a final upload failure. Continue full QA and checkpointing while resolving the upload. If the corrected retry still mismatches, preserve the local files and successful uploads, leave the branch ref unchanged for the incomplete candidate set, and report both attempts and the exact mismatch for recovery.

### 4. Full native QA, review, and repair

Apply [QA requirements](references/qa-requirements.md) to each candidate and exact final bytes. Run checks in bounded units—one candidate and one viewport/check group per Python cell where practical—and save the result and checkpoint immediately after each unit. A failure or timeout for one candidate/viewport must not erase previously saved results. Record whether it was a candidate check failure, harness error, or interrupted tool call, with the candidate digest and viewport. Repair every safe, independently verifiable native QA failure before packaging, even when image pixels are unavailable. Apply only bounded repairs and slot-specific retries as defined in [recovery procedures](references/recovery-procedures.md). A changed HTML file invalidates its prior digest-bound checks; rerun all affected native checks.

Run only the native static and Chromium checks in [QA requirements](references/qa-requirements.md), against the exact final candidate bytes. Do not retrieve or execute the official workflow runner or produce a separate image-review request. Use canonical Wix original URLs in production HTML and retain discovered renditions as provenance. Do not replace unavailable remote images with unrelated or guessed assets. If they do not load, mark remote images as unavailable under the known runtime limitation and classify screenshots as layout-only; continue geometry, contrast, navigation, interaction, and static checks. If the harness throws, capture its exception type, message, traceback, candidate digest, viewport, check group, and last successful checkpoint. Correct and smoke-test the harness before one bounded rerun of the affected checks; never label a harness exception as a candidate failure or PASS, and never replay the same failing cell unchanged.

### 5. Package evidence and decide completion

Follow [the ChatGPT-native deliverable and evidence contract](references/evidence-contracts.md). Run the in-session static checks and available Chromium checks from [QA requirements](references/qa-requirements.md); do not run repository validators. Report one `native_qa_status` for the actual ChatGPT QA scope, plus the informational `image_content_status`. `native_qa_status: PASS` means the exact final files passed every required static and executable browser check in this skill; it does not claim image pixels were reviewed. If browser capability is unavailable, deliver the candidates with `native_qa_status: PARTIAL` when static checks pass and rendered checks are blocked. Use `BLOCKED` only when exact candidate bytes or basic QA execution are unavailable; use `FAIL` for an executed required check that remains failed.

### 6. Save and report

Save the three standalone HTML candidates and required evidence in the run
output directory. Preserve the live assignment's job ID and lock ID in
evidence. Never select or claim a different job. Acquire and retain the single
global lock described in the worker lock reference; never write a heartbeat.

After full native QA passes, freeze the exact candidate bytes and publish the
manifest-listed evidence and its seven-day manifest as one commit to the existing
private `temp` branch under `evidence/<job-id>/lock-<lock-id>/`. Follow the
evidence contract for screenshots the GitHub tool cannot transfer: keep them
local, mark them `local_only`, and omit them from the manifest while still
publishing the candidate-matched QA and text evidence. The evidence must
describe and hash the candidate bytes already stored in the private results
path. Minify `native-qa.json` without dropping fields. If its full contents
cannot be placed into one tool call without truncation or unsafe manual relay,
proactively split detailed per-candidate checks into manifest-listed JSON
sidecars as described in the evidence contract; do not wait for an explicit
tool rejection or stop based only on its base64 character count. For every candidate/evidence file, read the exact local
bytes, compute byte count, SHA-256, and Git blob ID, base64-encode those bytes
in the runtime, and pass that value directly as the GitHub integration's
`create_blob` content argument with `encoding: base64`.
Do not display the base64 in user-facing chat. Before any production ref update,
compare each encoded request size with the limit proven by preflight. Never use
UTF-8 text writes or default UTF-8 blob mode for artifacts, because the
integration may normalize trailing newlines. Confirm the returned blob ID,
committed tree entry, and updated existing ref match; use `force: false`. Use
the same exact-byte method for the public nonce signal.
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
Build trees and commits on the existing branches and update refs with
`force: false`. If a ref update conflicts, reread that branch and rebuild the
commit on its latest head; make one corrected non-forced retry, never
force-push or create a branch. On a timeout or uncertain ref result, reread the
ref and tree before retrying so you do not duplicate or overwrite a successful
write. For a failed file upload, inspect the response, correct the arguments
or encoding, and make one retry for that file; if it still fails and another
documented write operation is exposed by the same GitHub integration, try
that route once. Do not repeat an unchanged request or loop. Preserve
successful blobs and commits while recovering, and continue independent local
QA/checkpoint work. Do not send the nonce until both private commits and their
blob/tree identities are confirmed. If the bounded recovery routes fail,
preserve the complete local package and report the exact unresolved operation;
do not misreport publication as complete or switch to lossy text transport.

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
