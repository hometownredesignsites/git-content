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

For a queue-worker invocation, the task also supplies `job_id`, integer `claim_epoch`, `worker_id`, and a run-specific output directory. Preserve the claim values exactly as given, and write the package into that directory so the scheduled worker can publish the same saved bytes after QA. Include `job_id` and `claim_epoch` in `evidence/native-qa.json`; do not infer them from the run ID, timestamps, or prior attempts. A standalone skill run without queue context may omit them.

## Workflow

Use the following compact sequence. Open linked references at the phase where they apply; do not load every detailed reference before preflight.

### 0. Preflight and execution profile

This skill targets an unattended ChatGPT session. Read [the runtime capability matrix](references/chatgpt-runtime-capability-matrix.md) and preflight Python, Chromium/Playwright, exact-byte rendering, writable downloadable output, and screenshots once before source research. The first Python cell must only create the fresh output and evidence directories and verify a canary write/read/delete there, with directory setup and file operations inside `try/except OSError`. Do not run source research or generation unless this output gate passes; report a failure in chat rather than writing into the denied path. Use Playwright's `async with` lifecycle and the active notebook loop correctly; see the runtime matrix. Perform only the in-session QA defined in [QA requirements](references/qa-requirements.md), using short, phase-specific Python cells written in this session. Validate the QA code before trusting its results: safely construct HTML strings, CSS, and JavaScript; make missing geometry explicit; stop after any failed cell; and distinguish harness errors from candidate check failures. Do not repeat deterministic failures without changing the harness or inputs. For transient Python/analysis-service errors, follow the bounded same-run recovery and checkpoint procedure in the runtime matrix; do not abandon a run solely because one tool invocation errored, and do not replay completed work. Do not fetch GitHub runner chunks, transfer repository scripts into Python Run, invoke workflow validators, or attempt the official 27-check suite. Test exact saved bytes at 1440×900 and 390×844; also measure contact layout at 768×900. Tie every result and screenshot to its SHA-256. When a contact form exists, capture and inspect focused desktop and mobile contact screenshots. If a completed capability check establishes that a required capability is unavailable while storage is available, continue generation and report only dependent checks as BLOCKED; do not repeatedly retry an executed failed preflight.

For a queue-worker invocation, complete the [worker GitHub preflight](references/worker-github-preflight.md) before claiming a production job. Use the exact branch and file paths listed there. A directory listing is not proof that a contract file is missing; open the named file. Do not create branches for generation or preflight. The existing private `temp` branch is the single evidence intermediary and is reused for every run. If a required repository operation cannot be confirmed without creating a branch or writing synthetic data to a production queue, evidence, or slot ref, report it as BLOCKED or UNVERIFIED and stop before claiming.

Image prefetch is not a prerequisite for generation or native QA. For Wix, preserve the discovered rendition URL in evidence and canonicalize its observed `/media/<asset-id>/v1/...` path to `/media/<asset-id>` in production HTML; never embed image bytes. Do not repeat known Wix retrieval probes for this runtime profile. Keep image-content status UNVERIFIED when pixels are unavailable, but do not let this block static, layout, geometry, contrast, or interaction QA. Screenshots with missing images are layout-only and cannot support claims about image relevance, crop, resolution, or alt accuracy. Never request credentials, submit a business form, or change the source site.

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

### 3. Validate, review, and repair

Apply [QA requirements](references/qa-requirements.md) to each candidate and exact final bytes. Repair every safe, independently verifiable native QA failure before packaging, even when image pixels are unavailable. Apply only bounded repairs and slot-specific retries as defined in [recovery procedures](references/recovery-procedures.md). A changed HTML file invalidates its prior digest-bound checks; rerun all affected native checks.

Run only the native static and Chromium checks in [QA requirements](references/qa-requirements.md), against the exact final candidate bytes. Do not retrieve or execute the official workflow runner or produce a separate image-review request. Use canonical Wix original URLs in production HTML and retain discovered renditions as provenance. Do not replace unavailable remote images with unrelated or guessed assets. If they do not load, mark remote images as unavailable under the known runtime limitation and classify screenshots as layout-only; continue geometry, contrast, navigation, interaction, and static checks.

### 4. Package and decide completion

Follow [the ChatGPT-native deliverable and evidence contract](references/evidence-contracts.md). Run the in-session static checks and available Chromium checks from [QA requirements](references/qa-requirements.md); do not run repository validators. Report one `native_qa_status` for the actual ChatGPT QA scope, plus the informational `image_content_status`. `native_qa_status: PASS` means the exact final files passed every required static and executable browser check in this skill; it does not claim image pixels were reviewed. If browser capability is unavailable, deliver the candidates with `native_qa_status: PARTIAL` when static checks pass and rendered checks are blocked. Use `BLOCKED` only when exact candidate bytes or basic QA execution are unavailable; use `FAIL` for an executed required check that remains failed.

### 5. Save and report

Save the three named standalone HTML files and the required core evidence files (`evidence/native-qa.json`, `evidence/index.md`, `evidence/candidate-ledger.json`, and `evidence/run-state.json`) in the requested directory or current task output location. Include all required digest-bound screenshots and supporting QA artifacts described in the evidence contract; list only artifacts actually written and verified. For a queue-worker invocation, use the provided output directory and copy the supplied `job_id` and integer `claim_epoch` exactly into `evidence/native-qa.json`. Emit the publisher-compatible report shape defined in [the evidence contract](references/evidence-contracts.md). After all checks pass, read the latest claimed job through the scheduled worker's GitHub integration and verify the job ID, worker ID, epoch, and unexpired lease. Get `result_slug` from that job record. Publish only the three candidate HTML files to `git-content-private:chatgpt-worker` at `results/<result_slug>/run-<job-id>-epoch-<claim-epoch>/`, using a conflict-checked update against the latest branch/file version. Publish the complete `evidence/` tree, including `native-qa.json`, screenshots, and manifests, to the private repository's existing `temp` branch at `evidence/<job-id>/epoch-<claim-epoch>/`; reuse this branch for every run and never create a per-run evidence branch. Include a `manifest.json` with schema version 1, exact job ID and epoch, `created_at_utc`, `expires_at_utc` exactly seven days later, and every evidence file's relative path, byte count, and SHA-256. Never put evidence on `chatgpt-worker`, the public repo, or a public Actions artifact. Read candidate files and every evidence file back from their respective private refs and verify exact bytes and digests. After uploading evidence, update `signal.json` on the public `git-content:worker-evidence-ready` signal branch with a fresh random nonce and no job, worker, or business data. Commit that change as the trigger; it must contain no candidate or evidence files. The push starts the public verifier scan. Record its commit SHA and wait for the Action run with the same `head_sha`; then require the verification job named `verify-<job-id>-epoch-<claim-epoch>` to pass and confirm it checked the same manifest digest. Do not call `repository_dispatch`; never put candidate or evidence files on the public branch. Only after those readbacks and the Action check pass, conditionally update the job record to `completed` with the candidate digests, QA report digest, and temp-branch manifest/path/digest/expiry metadata. Retry a conflict only after re-reading and confirming that the same claim is still current; never force-push, overwrite another epoch, or complete a job after a partial upload. Never publish a PARTIAL, FAIL, or BLOCKED package. A public `git-content` Actions workflow purges expired evidence from the existing private `temp` branch weekly, preserving unexpired entries and rewriting the branch to a fresh snapshot. This bounds reachable branch history; it does not guarantee immediate physical reclamation of unreachable Git objects. If the claim is stale, the integration is unavailable, a write conflicts, or remote candidate/evidence bytes cannot be verified, stop publication and report it separately from `native_qa_status`; do not change the QA report after hashing it. This publishes generation artifacts only; downstream content-post handoff is a separate worker step. Report per-file byte count and SHA-256, static and browser checks actually run, template conformance, source/form evidence, desktop/mobile measurements, screenshot classification, repairs, and evidence paths. State that image content remains UNVERIFIED when it was not visible. Identify any native check that could not run; do not list the official 27-check suite or external review as a required missing step.

## Completion gate

The task is complete for this skill when all three named files exist, are independent standalone HTML documents, and pass the ChatGPT-native static and available desktop, tablet contact-layout, and mobile Chromium checks against their exact final digests. Any post-QA edit invalidates affected results until rerun. Missing image pixels do not block this result; record `image_content_status: UNVERIFIED` and do not claim image approval. If browser QA is unavailable, deliver the files with a `PARTIAL` result and identify the unavailable checks. Do not report or imply workflow/official-suite QA.

## Safe output rule

Standalone runs create local POC files only unless the user separately requests a repository write. A queue-worker invocation is explicitly authorized to publish only a passing package to the private path assigned to its current job and epoch through the scheduled worker's GitHub integration. This publication stores candidate artifacts; it does not deploy or overwrite a business website.
