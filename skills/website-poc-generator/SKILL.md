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

For a queue-worker invocation, the task also supplies `job_id`, integer `claim_epoch`, `worker_id`, and a run-specific output directory. Preserve the claim values exactly as given. After the minimum pre-upload gate, stage the three exact HTML files in the assigned private results path so they survive a later runtime interruption; finish full native QA and publish its evidence afterward. Include `job_id` and `claim_epoch` in `evidence/native-qa.json`; do not infer them from the run ID, timestamps, or prior attempts. A standalone skill run without queue context may omit them.

## Workflow

Use the following compact sequence. Open linked references at the phase where they apply; do not load every detailed reference before preflight.

### 0. Preflight and execution profile

This skill targets an unattended ChatGPT session. Read [the runtime capability matrix](references/chatgpt-runtime-capability-matrix.md) and preflight Python, Chromium/Playwright, exact-byte rendering, writable downloadable output, and screenshots once before source research. In production queue mode, run the [worker GitHub publication preflight](references/worker-github-preflight.md) early unless this same persistent worker task chat already contains a passing result for the unchanged GitHub integration. Use the connected GitHub integration as the publishing route. For Git Data API publication, read each local file as raw bytes, base64-encode those bytes in the runtime, and pass the encoded value directly as the `content` argument of the GitHub integration's `create_blob` tool call with `encoding: base64`. This tool argument is the upload; do not print the payload in user-facing chat. Preflight must prove that this exact route creates the expected blob, commits it to an existing ref with `force: false`, and leaves the matching blob in the tree and updated ref. A raw fetch UnicodeDecodeError does not invalidate matching blob identity; the public verifier checks manifest SHA-256 values. A new chat without that result, a new account, or a changed integration must run the check. If an upload call fails, inspect the tool error and schema, correct the request, retry with the correction, and try other file-write operations exposed by the same GitHub integration before treating publication as blocked. Do not repeat an unchanged failing call. A failed or incomplete probe gates GitHub writes and the nonce, but it is not a reason to abandon a valid assignment: continue safe source research, generation, and QA locally, save exact files and checkpoints, and resume publication recovery when possible. Do not invent another service or use lossy text transport. The first Python cell must only create the fresh output and evidence directories and verify a canary write/read/delete there, with directory setup and file operations inside `try/except OSError`. Use Playwright's `async with` lifecycle and the active notebook loop correctly; see the runtime matrix. Perform only the in-session QA defined in [QA requirements](references/qa-requirements.md), using short, phase-specific Python cells written in this session. Validate the QA code before trusting its results: safely construct HTML strings, CSS, and JavaScript; make missing geometry explicit; stop dependent checks after a failed cell; for a harness assertion, inspect its returned values and traceback, repair the harness or fixture, then rerun every affected check against the exact saved candidate bytes; and distinguish harness errors from candidate check failures. Do not repeat deterministic failures without changing the harness or inputs. For transient Python/analysis-service errors, follow the bounded same-run recovery and checkpoint procedure in the runtime matrix; do not abandon a run solely because one tool invocation errored, and do not replay completed work. Do not fetch GitHub runner chunks, transfer repository scripts into Python Run, invoke workflow validators, or attempt the official 27-check suite. Test exact saved bytes at 1440×900 and 390×844; also measure contact layout at 768×900. Tie every result and screenshot to its SHA-256. When a contact form exists, capture and inspect focused desktop and mobile contact screenshots. If a completed Python/browser capability check establishes that QA capability is unavailable while storage is available, continue safe generation and report only dependent checks as BLOCKED. Do not abandon recoverable GitHub failures or repeat an unchanged failed preflight.

**Binary upload clarification:** Base64 passed as the `content` value of `create_blob` with `encoding: base64` is the approved exact-byte upload. Although the API argument is a string, this is not a UTF-8/text-file fallback. Never transcode the file to UTF-8 or display the base64 in user-facing chat. Read the local file bytes, encode them in the runtime, and supply that encoded value only in the GitHub tool call.

For a queue-worker invocation, read the current assignment from the private `current-todo/assignment.json` path described in the [worker handoff reference](references/worker-github-preflight.md). Worker accounts check this shared inbox on staggered daily schedules; the dispatcher assigns at most one job, with a 36-hour pickup lease. A matching heartbeat starts a renewable 60-minute active inactivity window. If no newer matching heartbeat arrives within 60 minutes, the hourly dispatcher expires that claim, preserves its history, and republishes the same job at a higher epoch, regardless of old invocation IDs or a later pickup expiry still shown in the assignment. The GitHub dispatcher owns queue selection, claim epochs, lease recovery, verification, completion, and slot handoff. The worker handles only its assigned customer, renews its lease by writing the current-todo heartbeat mailbox, stages the HTML candidates after the minimum pre-upload gate, completes full QA, publishes evidence, and sends the public nonce only after full QA passes. Do not claim another job, inspect downstream Action runs, or update completion state.

If a production attempt is resumed in a different chat/account/runtime, do not require access to the previous runtime's local directory. Follow the staged production-recovery rule in the runtime capability matrix. Candidate files present without an evidence manifest or signal are a provisional checkpoint: fetch and rehash them, then finish full QA on those exact bytes; apply and upload a correction only while evidence and signal are still absent. Once full QA passes, freeze the candidate bytes and publish matching evidence. If full QA and evidence are already published but the signal is absent, verify their exact digests and send only the signal. If local work is unavailable and no reusable candidate checkpoint exists, use a verified attached package or start a fresh local run under the same live assignment after confirming the prior worker stopped. Never reuse an old local path or hash, and never change or reclaim the live assignment.

Image prefetch is not a prerequisite for generation or native QA. For Wix, preserve the discovered rendition URL in evidence and canonicalize its observed `/media/<asset-id>/v1/...` path to `/media/<asset-id>` in production HTML; never embed image bytes. Do not repeat known Wix retrieval probes for this runtime profile. Keep image-content status UNVERIFIED when pixels are unavailable, but do not let this block static, layout, geometry, contrast, or interaction QA. Screenshots with missing images are layout-only and cannot support claims about image relevance, crop, resolution, or alt accuracy. Never request credentials, submit a business form, or change the source site.

### Access failures: recover and continue

Do not treat a blocked website, unavailable Web Search tool, or failed remote-image load as an automatic stop for the run. Follow the bounded fallback in [source research and contact rules](references/source-research.md), record which routes were actually tried, and use only facts supported by the assignment or captured sources. Omit unknown services, locations, contact details, claims, and form fields; never fill gaps with guesses. A source URL or category fallback already allowed by the image policy remains usable when this runtime cannot fetch it; do not require `naturalWidth > 0`, pixel inspection, or a license check before generating. Image bytes, pixels, relevance, and resolution are informational and may remain UNVERIFIED; they do not block candidate generation or native QA. If an image is unavailable, classify screenshots as layout-only and continue all checks that do not depend on image pixels.

Distinguish **continue-work limitations** from **hard stops**. An optional source or image route failing means record the limitation and continue. A transient Python/tool-service error uses the bounded recovery in the runtime matrix; do not abandon completed work or rerun the same failed request unchanged. A changed assignment, rejected heartbeat, or unavailable output storage blocks repository writes. If verified inputs are too limited to write truthful business content, do not upload candidates. A provisional private candidate checkpoint is allowed only after the minimum pre-upload gate below; it is not QA approval, release, or completion. If full QA is unavailable or remains incomplete, leave `native_qa_status` accurate and withhold the evidence package and public nonce. Never signal or complete a job unless the current assignment is valid and full `native_qa_status` is `PASS`.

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

For queue work, publish the three files together to the assigned private `results/<result_slug>/run-<job-id>-epoch-<claim-epoch>/` path as a **provisional candidate checkpoint**. Verify each blob identity, tree entry, and non-forced ref update. This private checkpoint is not QA approval or release-ready output; no verifier, content-post handoff, or completion action runs from this private results commit. Record `candidate_checkpoint: PUBLISHED` and `native_qa_status: PENDING` in the local run-state checkpoint. If the upload fails, preserve the exact local files and continue full QA while recovering the upload route.

### 4. Full native QA, review, and repair

Apply [QA requirements](references/qa-requirements.md) to each candidate and exact final bytes. Repair every safe, independently verifiable native QA failure before packaging, even when image pixels are unavailable. Apply only bounded repairs and slot-specific retries as defined in [recovery procedures](references/recovery-procedures.md). A changed HTML file invalidates its prior digest-bound checks; rerun all affected native checks.

Run only the native static and Chromium checks in [QA requirements](references/qa-requirements.md), against the exact final candidate bytes. Do not retrieve or execute the official workflow runner or produce a separate image-review request. Use canonical Wix original URLs in production HTML and retain discovered renditions as provenance. Do not replace unavailable remote images with unrelated or guessed assets. If they do not load, mark remote images as unavailable under the known runtime limitation and classify screenshots as layout-only; continue geometry, contrast, navigation, interaction, and static checks.

### 5. Package evidence and decide completion

Follow [the ChatGPT-native deliverable and evidence contract](references/evidence-contracts.md). Run the in-session static checks and available Chromium checks from [QA requirements](references/qa-requirements.md); do not run repository validators. Report one `native_qa_status` for the actual ChatGPT QA scope, plus the informational `image_content_status`. `native_qa_status: PASS` means the exact final files passed every required static and executable browser check in this skill; it does not claim image pixels were reviewed. If browser capability is unavailable, deliver the candidates with `native_qa_status: PARTIAL` when static checks pass and rendered checks are blocked. Use `BLOCKED` only when exact candidate bytes or basic QA execution are unavailable; use `FAIL` for an executed required check that remains failed.

### 6. Save and report

Save the three standalone HTML candidates and the required evidence files in the
run output directory. For a queue assignment, preserve the supplied `job_id`,
`claim_epoch`, and `worker_id` in the evidence. Do not claim a job yourself:
read the private assignment at `private_automation/queue/generation/current-todo/assignment.json`
and process only that assignment.

While the assignment is active, update the private
`private_automation/queue/generation/current-todo/heartbeat.json` mailbox at
least every 15 minutes with the exact job ID, claim epoch, worker ID, and current
UTC timestamp. A public GitHub Action consumes fresh, matching heartbeats and
renews the lease. Stop if the assignment changes or the heartbeat is rejected.

After full native QA passes, freeze the exact candidate bytes and publish the
full evidence folder and its seven-day manifest as one commit to the existing
private `temp` branch under `evidence/<job-id>/epoch-<claim-epoch>/`. The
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
start with `evidence/<job-id>/epoch-<claim-epoch>/`; do not use paths relative
only to the evidence directory. Do not include `manifest.json` in its own file
list.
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

Standalone runs create local POC files only unless the user separately requests a repository write. A queue-worker invocation is explicitly authorized to publish only a passing package to the private path assigned to its current job and epoch through the scheduled worker's GitHub integration. This publication stores candidate artifacts; it does not deploy or overwrite a business website.
## Invocation lock ownership (required in queue mode)
At the start of a genuinely new worker invocation, generate one UUID v4 named `invocation_id`. Keep it unchanged across tool retries and continuations of that same invocation; do not generate a replacement just because a tool failed or the conversation continued. Save it with the job ID, claim epoch, and worker ID in the local `evidence/run-state.json` checkpoint before the first heartbeat write, and include it in every progress or handoff report so the same invocation can recognize its own pulse. A new chat or separately scheduled execution is a new invocation and gets a fresh ID. Do not derive this ID from `worker_id`, job ID, or claim epoch; those identify the dispatcher claim, not this execution.
Every new `current-todo/heartbeat.json` write must contain `schema_version`, `job_id`, `claim_epoch`, `worker_id`, `invocation_id`, and `heartbeat_at_utc`. The private heartbeat schema permits a missing ID only to read a legacy lock created before this change; a missing ID is an unknown owner and is never a match for your invocation.
Before writing or renewing the heartbeat, reread the live assignment and mailbox. Require the assignment's job ID, epoch, and worker ID to match the job being processed. If the current heartbeat matches those claim fields and its `invocation_id` equals the ID saved for this invocation, it is this invocation's own lock: renew it with the same ID and continue; do not classify it as another worker. If a same-invocation continuation cannot recover its ID from the checkpoint or conversation history, do not guess or adopt the mailbox. If the heartbeat has a different ID and is less than 60 minutes old, another invocation may be active—even when `worker_id` is identical. Stand down without overwriting it. A fresh legacy heartbeat without an ID is also an unknown owner and must not be overwritten.
If no heartbeat exists during the original 36-hour pickup lease, the first worker may create it with its ID using the supported non-forced update to the existing private `chatgpt-worker` branch. Continue to heartbeat at least every 15 minutes, always with the same ID. If a matching heartbeat is 60 minutes old or more, do not overwrite it, clear it, or take over its epoch. The hourly public dispatcher alone expires the claim, preserves attempt history, clears the stale heartbeat, and publishes a new assignment with a higher epoch. Wait for dispatcher recovery, reread the inbox, and proceed only under the newly published claim. If the heartbeat is missing after an active lease began, wait for dispatcher recovery instead of reconstructing the lock. Historical invocation IDs do not block reclaim after 60 minutes. Do not change the dispatcher-assigned worker ID, job, epoch, or assignment.
A heartbeat timestamp identifies recent activity only when it matches the current job and epoch. The invocation ID distinguishes concurrent executions while the pulse is fresh; it does not extend the lease. The dispatcher owns claim expiry, recovery, epoch increments, and assignment publication.
