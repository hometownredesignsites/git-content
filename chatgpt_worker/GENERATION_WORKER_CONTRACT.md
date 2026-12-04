# Generation worker handoff contract

This contract connects one claimed `chatgpt-worker` queue job to the
`website-poc-generator` skill. A single worker handles all three candidates for
one customer. This flow creates local proof-of-concept files; it does not deploy
a site or modify `content-post`.

## Map a claimed job to the skill

The private queue claim is authoritative. Use the `job.row` fields as follows:

| Queue field | Skill input |
| --- | --- |
| `website` | Required source website URL |
| `business` | Optional business name when the site identity is unclear |
| `category` | Unverified context only; verify any facts against the source |
| `location` | Unverified context only; use as a fact only if confirmed by the site |

Run the installed `website-poc-generator` skill in the active ChatGPT session.
Do not translate this contract into GitHub Actions or call the legacy
`chatgpt` generator. The required core outputs are these independent files:

- `candidate-forty.html`
- `candidate-landed.html`
- `candidate-story.html`
- `evidence/native-qa.json`
- `evidence/index.md`
- `evidence/candidate-ledger.json`
- `evidence/run-state.json`

The complete local evidence package also includes all digest-bound screenshots
and other supporting QA artifacts required by the skill. The list above is the
core output set, not a limit on referenced evidence files.

Use the skill's exact-byte static and Chromium QA requirements. After the minimum
pre-upload gate, the worker may stage the three private HTML candidates as a
provisional checkpoint so a runtime interruption does not lose them. The
checkpoint is not a QA pass or approval for downstream use. Complete full QA on
the exact uploaded bytes; while evidence and signal are absent, a required
correction may update the provisional files, followed by affected QA retests.
Freeze the candidate set only after full QA passes. Publish evidence only for
those final candidate digests, and do not send the signal or complete the job
unless aggregate native QA is `PASS`. A transient runtime interruption or
harness error is neither a candidate failure nor a pass; follow the skill's
harness recovery steps and inspect returned values before classifying a
smoke-test failure. Do not complete the queue job when aggregate native QA is
`PARTIAL`, `FAIL`, or `BLOCKED`.

## Simulation mode

Simulation jobs use the private contract at
`git-content-private:chatgpt-worker/private_automation/queue/generation/simulation/job.schema.json`.
They are local-only inputs, never placed in
`private_automation/queue/jobs/`, and are never imported by queue reconciliation.
Do not call `claim-next`, `complete`, the High-site poller, the legacy Action, or
any `content-post` operation for a simulation. Keep the core output set and
supporting evidence under the task's output directory and report the QA
evidence in the task; do not push simulation artifacts to either repository.

The simulation proves the skill invocation and QA contract only. Existing
Git-backed queue tests cover the claim and persistence mechanics. It does not
prove the GitHub poller or the future production artifact push.

## Production result publication

The hourly GitHub dispatcher claims one job and writes the private
`current-todo/assignment.json` inbox. The ChatGPT scheduled worker reads that
assignment and processes only its job; it does not poll or claim the queue.
Candidate generation remains in the ChatGPT session. The worker must have
permission to upload files to private results, private `temp`, and the public
nonce-only signal branch.

### Ownership protocol selector

Read the live assignment before acting. If it contains
`lock_protocol: "in-progress-file-v1"`, follow the skill's
`references/worker-lock-protocol.md`; the epoch and heartbeat rules below are
inactive for that assignment. If it has no protocol marker and contains
`claim_epoch`, it remains a legacy assignment and the existing epoch/heartbeat
rules below still apply. Never mix protocols. The simplified mode is not active
until the dispatcher and private queue schema publish its marker.

Each worker account checks the shared assignment once daily at its staggered
schedule time. Use the exact `job_id`, `claim_epoch`, and `worker_id` in the
current assignment. Do not claim a different job. The initial claim has a
36-hour pickup lease. A matching heartbeat mailbox pulse starts a 60-minute
active inactivity window; every later matching pulse refreshes that window.
While working, update
`current-todo/heartbeat.json` at least every 15 minutes with those values and a
fresh UTC timestamp. A public GitHub Action validates the pulse and renews the
lease using a fenced update. The public hourly dispatcher also reads the latest
matching mailbox pulse from the same private branch snapshot. If no newer pulse
arrives for 60 minutes, the dispatcher expires the claim on its next run, even
if the assignment still shows the longer pickup lease. It preserves attempt
history, clears the stale mailbox, and claims the same queued job with a higher
epoch. Any worker account may process that new assignment; prior invocation IDs
and attempt history do not block it. In an ordinary scheduled invocation, a
fresh pulse with a different invocation ID means another execution may be active
and the invocation must stand down. A pulse at least 60 minutes old is not a
lock to replace directly: wait for the dispatcher to publish the next epoch.
If the mailbox is absent during the original pickup lease, the first worker may
acquire it. If it is absent after an active lease began, wait for dispatcher
recovery. Resume the same assignment only while the live assignment and job
still match the exact job, epoch, and worker IDs, the claim lease is unexpired,
and no other worker is active. Inspect the current private
candidate/evidence refs and public signal before resuming. A complete candidate
set is immutable: fetch and rehash it, rerun QA on its exact bytes, and never
overwrite it. If the candidates exist without a manifest or signal, publish
only the missing evidence. If both private stages are complete and valid but
there is no signal, publish only the missing signal. If nothing is published,
resume from accessible verified local/attached artifacts or use a fresh local
run under the same claim. Partial or mismatched candidate/evidence state, an
uncertain signal write, or an existing result requires operator
reconciliation. Do not regenerate a complete candidate set because a later
publication stage failed. Write the matching heartbeat mailbox under that
existing claim.
The Action, not the worker, applies the fenced lease update. Stop if the
assignment changed, the lease expired, another worker may still be active, or
the heartbeat is rejected/superseded. If the worker context is lost and those
same-claim recovery conditions are not met, an operator may use
`queue_manager.py release-claim` after confirming the worker has stopped;
otherwise let the lease expire. The dispatcher then issues a new, higher epoch,
fencing off the old attempt.

The skill writes one run-specific output directory. Pass the exact claim values,
source row, and output directory into the skill. After the minimum pre-upload
gate, write the three HTML files under the assigned
`results/<result_slug>/run-<job-id>-epoch-<claim-epoch>/` path on private
`chatgpt-worker` as a provisional checkpoint. Verify exact bytes and Git blob
identity. Complete the full static and Chromium QA against those uploaded bytes.
Before an evidence manifest or signal exists, a QA correction may update the
provisional candidate files; reupload changed bytes and rerun all affected
checks. Once full QA passes, freeze the candidates and publish the complete
evidence tree to private `temp` under `evidence/<job-id>/epoch-<claim-epoch>/`,
with a manifest expiring exactly seven days after creation and byte counts and
SHA-256 values for every evidence file. Every manifest `files[].path` must be
repository-root-relative and start with `evidence/<job-id>/epoch-<claim-epoch>/`
(for example, `evidence/<job-id>/epoch-<claim-epoch>/native-qa.json`), not
relative only to the evidence directory. List payload files only; do not list
`manifest.json` inside its own file array. After candidate and evidence commits
are confirmed and native QA is `PASS`, update only `signal.json` on the public
`worker-evidence-ready` branch with a fresh random nonce. Include no customer,
job, worker, candidate, or evidence data in that public commit.

Write the three HTML files under
`results/<result_slug>/run-<job-id>-epoch-<claim-epoch>/` on the private
`chatgpt-worker` branch. Write the complete evidence tree to the private `temp`
branch under `evidence/<job-id>/epoch-<claim-epoch>/`, with a manifest expiring
exactly seven days after creation and byte counts and SHA-256 values for every
evidence file. Every manifest `files[].path` must be repository-root-relative
and start with `evidence/<job-id>/epoch-<claim-epoch>/` (for example,
`evidence/<job-id>/epoch-<claim-epoch>/native-qa.json`), not relative only to
the evidence directory. List payload files only; do not list `manifest.json`
inside its own file array. After upload succeeds, update only `signal.json` on the public
`worker-evidence-ready` branch with a fresh random nonce. Include no customer,
job, worker, candidate, or evidence data in that public commit.

Before first production generation in a persistent worker task chat, and after
an integration change, follow the skill's worker GitHub preflight. A fresh chat
without a passing result must run it. Use the connected GitHub integration as
the publishing route. For Git Data API writes, read an exact local runtime file
as bytes, base64-encode it in the runtime, and pass that value directly to the
integration's `create_blob` call with `encoding: base64`; do not display the
payload in user-facing chat. Prove that this operation commits to the existing
`temp` ref without force and that the expected Git blob SHA appears in the
create response, tree entry, and updated ref. A raw binary fetch that fails on
UTF-8 decoding does not fail this check if the blob ID, tree entry, and ref all
match. The public verifier checks artifact SHA-256 values. If a call fails,
inspect the error and tool schema, correct the request, retry up to three times
when the failure is recoverable, and try another file-write operation exposed
by the same GitHub integration if available. Do not repeat an unchanged call,
switch to text transport, or split payloads to bypass a request limit. A failed
probe gates publication but does not require abandoning a valid assignment:
continue local source research, generation, and QA, preserve the exact files
and checkpoint, and resume publication recovery. Report the concrete
unresolved operation only after the available GitHub write paths have been
tried.

Use the connected GitHub integration's Git Data API for exact-byte artifact
publication. For every candidate, evidence file, manifest, and signal file,
compute byte counts and SHA-256 from the original raw bytes, base64-encode those
bytes in the runtime, and pass the result directly as the `create_blob` tool
argument with `encoding: base64`. Do not display payloads in user-facing chat.
Do not use UTF-8 text-file writes or default UTF-8 blob encoding because the
integration may normalize final newlines. Publish the three candidate files
as one commit to the private results branch first; publish the full evidence
package and manifest as one commit to the existing private `temp` branch
second. If evidence publication fails after the candidate commit succeeds,
retain the candidates and report the recoverable partial state. Do not send the
public signal until both private commits succeed. Create each tree and commit
against the observed head of its existing branch, then advance that existing
ref with `force: false`. On a
non-fast-forward conflict, reread the branch head and rebuild the tree/commit;
never force-push or create a branch. If the GitHub integration rejects a file
or cannot pass it to the write operation, inspect the error, correct and retry
up to three times when recoverable, and try another write operation exposed by
the same integration if available. Reconcile uncertain ref outcomes by reading
the current ref and tree before retrying. If every supported route fails,
preserve the exact package and checkpoint, report the path and unresolved
operation, and withhold the signal.

After the upload and nonce push succeed, the worker's part is complete. It does
not wait for, inspect, or interpret later GitHub Action runs. The public
verifier Action checks the current claim, manifest expiry, evidence bytes,
native QA report, and all three candidate bytes. It then completes the job and
marks the `current-todo` assignment complete using a fenced update. Successful
verification immediately triggers the dispatcher to offer the next eligible
customer; its hourly schedule remains the recovery/backstop.
Verification failures never mark a job completed. Never publish PARTIAL, FAIL,
or BLOCKED output.

The weekly public `git-content` Action prunes expired entries from the existing
private `temp` branch. The existing `publish_result.py` remains a local Git
publisher/validator and is not the production scheduled-runner write path.
The persisted result record is built from exact bytes:

```json
{
  "run_path": "results/<result_slug>/run-<job-id>-epoch-<claim-epoch>",
  "qa_status": "PASS",
  "evidence_policy": "private_temp_branch_7d",
  "artifact_commit": "<40-character private candidate commit>",
  "qa_evidence": {"filename": "evidence/native-qa.json", "bytes": 1, "sha256": "<64 lowercase hex>"},
  "evidence_temp": {
    "branch": "temp",
    "path": "evidence/<job-id>/epoch-<claim-epoch>",
    "created_at_utc": "<UTC timestamp>",
    "expires_at_utc": "<created_at_utc plus seven days>",
    "manifest_sha256": "<64 lowercase hex>",
    "file_count": 1,
    "total_bytes": 1
  },
  "candidates": {
    "forty": {"filename": "candidate-forty.html", "bytes": 1, "sha256": "<64 lowercase hex>", "qa_status": "PASS"},
    "landed": {"filename": "candidate-landed.html", "bytes": 1, "sha256": "<64 lowercase hex>", "qa_status": "PASS"},
    "story": {"filename": "candidate-story.html", "bytes": 1, "sha256": "<64 lowercase hex>", "qa_status": "PASS"}
  }
}
```

Replace the illustrative placeholders only with measured values. The publisher
performs this operation automatically. Never put customer rows, HTML, or
screenshots in public logs or the public repository.

## Existing content-post handoff

After a generation job reaches `completed` with `qa_status: PASS`, the public
`git-content` workflow `.github/workflows/content-post-slot-orchestrator.yml`
runs after a successful evidence-verifier workflow and also scans pending
handoffs on its hourly schedule as a backstop. It runs
`chatgpt_worker/scripts/handoff_content_post.py --all-pending`. Do not require
the ChatGPT Scheduled task or its GitHub connector to clone repositories or
write slot branches. Keep this workflow in the public `git-content` repository
to use public-repository Actions; do not add workflows to `git-content-private`
or `content-post`.

The public Actions runner uses `PRIVATE_RESULTS_TOKEN` to read and update
`git-content-private:chatgpt-worker` and `CONTENT_POST_DISPATCH_TOKEN` to update
the three private slot branches. The handoff must reserve one stable
numeric-numeric batch ID in the generation job before writing slots, preserve
the established paths and metadata, and independently fetch and verify the
exact bytes and metadata for all three immutable queue snapshots before
marking the generation job `handed_off`. A partial failure remains pending and
is safe to retry. This handoff does not write the content-post ledger, assign a
worker, or change the existing orchestrator or repair workflow. For downstream
compatibility, `site_slug` is derived from the website host by the same rule
used by the legacy publisher; it is not copied from the private results
folder's `result_slug`.
## Invocation lock identity
Each ChatGPT execution is one invocation. Generate one UUID v4 as `invocation_id` at invocation start and keep it unchanged across tool retries and continuations of that same invocation. Save it with the job ID, epoch, and worker ID in `evidence/run-state.json` before the first heartbeat write, and include it in progress and handoff reports. A new chat or separately scheduled execution uses a fresh ID; a continuation must recover and reuse its original ID rather than minting another. If that ID cannot be recovered, do not guess or adopt the current heartbeat. This ID identifies the process holding the heartbeat mailbox; it does not replace the dispatcher `worker_id`, job ID, or claim epoch.
Every new heartbeat write includes `invocation_id` alongside the exact assigned job ID, claim epoch, worker ID, and UTC timestamp. Before writing, reread the assignment and heartbeat. A matching claim tuple plus the invocation ID saved for this execution means this execution owns the current lock and should renew it, not stand down. A fresh heartbeat with a different invocation ID is another execution, even if its worker ID matches. A legacy heartbeat without an ID is an unknown owner and can never be treated as self. Do not overwrite a fresh other/unknown-owner heartbeat. If the mailbox is absent during the pickup lease, the first worker may acquire it. If the heartbeat is 60 minutes old or more, do not clear or replace it from the worker; the hourly dispatcher alone expires that claim, preserves attempt history, clears the stale mailbox, and publishes a new epoch. Wait for that assignment and proceed only under its current IDs. Keep renewing at least every 15 minutes. The invocation ID does not extend the lease or block expiry.
