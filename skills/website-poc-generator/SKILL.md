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

For a queue-worker invocation, read the live assignment and follow exactly one ownership protocol: the simplified `in-progress-file-v1` protocol when the assignment advertises it, or the legacy epoch/heartbeat protocol when the assignment contains `claim_epoch` and has no lock-protocol marker. Never mix the two. Preserve whichever job and ownership identifiers the selected protocol supplies. After the minimum pre-upload gate, stage the three exact HTML files in the assigned private results path so they survive a later runtime interruption; finish full native QA and publish its evidence afterward. Include `claim_epoch` in evidence only for a legacy assignment; use `lock_id` for the simplified protocol. A standalone skill run without queue context may omit queue identifiers.

## Workflow

Use the following compact sequence. Open linked references at the phase where they apply; do not load every detailed reference before preflight.

### 0. Preflight and execution profile

This skill targets an unattended ChatGPT session. Before source research, create a fresh writable output directory and perform one marker write/read/delete. Check Python and available Chromium/Playwright once, then continue with the run. Do not repeat setup checks after ordinary tool retries when the capability is unchanged. In queue mode, select the ownership protocol from the live assignment as described in [the worker lock reference](references/worker-lock-protocol.md). Legacy assignments continue to follow the legacy GitHub handoff reference; `in-progress-file-v1` assignments do not require its synthetic upload probe. Use the connected GitHub integration to publish actual files as exact base64 Git blobs and verify their returned blob IDs, committed tree entries, and non-forced ref updates. If an upload fails, inspect the tool error, correct the request, and retry with the correction; continue generation, QA, and checkpointing while publication recovers. Never switch to lossy text transport or expose base64 in chat. Follow the runtime matrix for transient tool-service failures, and do not replay completed work. Perform only the in-session QA defined in [QA requirements](references/qa-requirements.md), using short, phase-specific Python cells written in this session. Validate QA code before trusting results; distinguish harness errors from candidate failures and rerun affected checks against exact saved bytes after a correction. Do not fetch GitHub runner chunks, transfer repository scripts into Python Run, invoke workflow validators, or attempt the official 27-check suite. Test exact saved bytes at 1440×900 and 390×844; also measure contact layout at 768×900. Tie every result and screenshot to its SHA-256. When a contact form exists, capture and inspect focused desktop and mobile contact screenshots. If QA capability is unavailable while storage is available, continue safe generation and report only dependent checks as BLOCKED.

**Binary upload clarification:** Base64 passed as the `content` value of `create_blob` with `encoding: base64` is the approved exact-byte upload. Although the API argument is a string, this is not a UTF-8/text-file fallback. Never transcode the file to UTF-8 or display the base64 in user-facing chat. Read the local file bytes, encode them in the runtime, and supply that encoded value only in the GitHub tool call.

For a queue-worker invocation, read the live private `current-todo/assignment.json` once and process only that assigned customer. In the simplified protocol, the dispatcher publishes one assignment and workers serialize on the single global `current-todo/in-progress.json` lock. A worker with an unexpired lock for any customer stands down. Lock acquisition is one atomic non-forced update; a conflict means another worker won. The lock has a fixed expiry and no heartbeat renewal. The dispatcher owns expired-lock recovery, verification, completion, and slot handoff. Existing assignments that still contain `claim_epoch` and lack `lock_protocol: "in-progress-file-v1"` remain on the legacy epoch/heartbeat protocol until the dispatcher and private schemas are migrated. Do not infer migration from this skill text alone. In either mode, the worker handles only its assigned customer, stages HTML candidates after the minimum pre-upload gate, completes full QA, publishes evidence, and sends the public nonce only after full QA passes. Do not claim another job, inspect downstream Action runs, or update completion state.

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

For queue work, publish the three files together to the assigned private results path as a **provisional candidate checkpoint**. Use `results/<result_slug>/run-<job-id>-lock-<lock-id>/` for `in-progress-file-v1`, or `results/<result_slug>/run-<job-id>-epoch-<claim-epoch>/` for a legacy assignment. Verify each blob identity, tree entry, and non-forced ref update. This private checkpoint is not QA approval or release-ready output; no verifier, content-post handoff, or completion action runs from this private results commit. Record `candidate_checkpoint: PUBLISHED` and `native_qa_status: PENDING` in the local run-state checkpoint. If the upload fails, preserve the exact local files and continue full QA while recovering the upload route.

### 4. Full native QA, review, and repair

Apply [QA requirements](references/qa-requirements.md) to each candidate and exact final bytes. Repair every safe, independently verifiable native QA failure before packaging, even when image pixels are unavailable. Apply only bounded repairs and slot-specific retries as defined in [recovery procedures](references/recovery-procedures.md). A changed HTML file invalidates its prior digest-bound checks; rerun all affected native checks.

Run only the native static and Chromium checks in [QA requirements](references/qa-requirements.md), against the exact final candidate bytes. Do not retrieve or execute the official workflow runner or produce a separate image-review request. Use canonical Wix original URLs in production HTML and retain discovered renditions as provenance. Do not replace unavailable remote images with unrelated or guessed assets. If they do not load, mark remote images as unavailable under the known runtime limitation and classify screenshots as layout-only; continue geometry, contrast, navigation, interaction, and static checks.

### 5. Package evidence and decide completion

Follow [the ChatGPT-native deliverable and evidence contract](references/evidence-contracts.md). Run the in-session static checks and available Chromium checks from [QA requirements](references/qa-requirements.md); do not run repository validators. Report one `native_qa_status` for the actual ChatGPT QA scope, plus the informational `image_content_status`. `native_qa_status: PASS` means the exact final files passed every required static and executable browser check in this skill; it does not claim image pixels were reviewed. If browser capability is unavailable, deliver the candidates with `native_qa_status: PARTIAL` when static checks pass and rendered checks are blocked. Use `BLOCKED` only when exact candidate bytes or basic QA execution are unavailable; use `FAIL` for an executed required check that remains failed.

### 6. Save and report

Save the three standalone HTML candidates and required evidence in the run
output directory. Preserve the live assignment's identifiers in evidence.
Never select or claim a different job. For `in-progress-file-v1`, acquire and
retain the single global lock described in the worker lock reference; do not
write a heartbeat. For a legacy assignment with `claim_epoch` and no lock
protocol marker, follow the legacy heartbeat instructions in the worker GitHub
reference so the live dispatcher continues to recognize the assignment.

After full native QA passes, freeze the exact candidate bytes and publish the
full evidence folder and its seven-day manifest as one commit to the existing
private `temp` branch. Use `evidence/<job-id>/lock-<lock-id>/` for the
simplified lock protocol and `evidence/<job-id>/epoch-<claim-epoch>/` for a
legacy assignment. The
evidence must describe and hash the candidate bytes already stored in the
private results path. For every candidate/evidence file, read the exact local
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
start with `evidence/<job-id>/lock-<lock-id>/` for the simplified protocol or
`evidence/<job-id>/epoch-<claim-epoch>/` for a legacy assignment; do not use
paths relative only to the evidence directory. Do not include `manifest.json`
in its own file list.
Build trees and commits on the existing branches and update refs with
`force: false`. If a ref update conflicts, reread that branch and rebuild the
commit on its latest head; never force-push or create a branch. On a tool error,
inspect the response, correct the arguments or encoding, and retry; for a
timeout or uncertain ref result, reread the ref and tree before retrying so you
do not duplicate or overwrite a successful write. If an individual file is
rejected, retry that file through another supported write operation exposed by
the same GitHub integration. Preserve successful blobs and commits while
recovering. Do not send the nonce until both private commits and their blob/tree
identities are confirmed. If all supported GitHub write routes fail, preserve
the complete local package and report the exact unresolved operation; do not
misreport publication as complete or switch to lossy text transport.

The upload is the end of the worker's publication step. Do not read back the
remote files, inspect GitHub Action runs, or update queue completion state. The
public GitHub Actions verify the uploaded candidate and evidence bytes, mark
the job complete, and advance the current-todo assignment. Report local QA
results, uploaded paths, and whether each upload operation succeeded. If an
upload fails, report the failure without claiming completion.
## Completion gate

The task is complete for this skill when all three named files exist, are independent standalone HTML documents, and pass the ChatGPT-native static and available desktop, tablet contact-layout, and mobile Chromium checks against their exact final digests. Any post-QA edit invalidates affected results until rerun. Missing image pixels do not block this result; record `image_content_status: UNVERIFIED` and do not claim image approval. If browser QA is unavailable, deliver the files with a `PARTIAL` result and identify the unavailable checks. Do not report or imply workflow/official-suite QA.

## Safe output rule

Standalone runs create local POC files only unless the user separately requests a repository write. A queue-worker invocation is authorized to publish only to the private results and evidence paths assigned to its current job and selected ownership protocol, using the scheduled worker's GitHub integration. In lock mode, include the current `lock_id`; in legacy mode, include the assigned epoch. This publication stores candidate artifacts; it does not deploy or overwrite a business website.
## Queue ownership

Select the protocol from the live assignment; see
[`worker-lock-protocol.md`](references/worker-lock-protocol.md). In the
simplified `in-progress-file-v1` mode, use one global in-progress lock with a
fixed expiry and no worker heartbeat. Store its `lock_id` in the local run
checkpoint. Only the dispatcher/verifier removes the lock after verified
completion or expiry; the worker never clears it directly. A late run whose
lock ID is no longer current cannot signal completion.

For an existing legacy assignment that contains `claim_epoch` but no
`lock_protocol` marker, retain the current heartbeat protocol for that job.
Keep one invocation ID across retries/continuations, update its matching
heartbeat at the required interval, and let the current dispatcher handle
expiry and epoch recovery. A new lock protocol is active only after the live
dispatcher publishes its marker; editing this skill does not migrate queue
records or Actions.
