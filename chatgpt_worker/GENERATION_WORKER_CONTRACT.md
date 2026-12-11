# Generation worker contract

The ChatGPT worker creates three independent website candidates for the one
customer in `git-content-private:chatgpt-worker` at
`private_automation/queue/generation/current-todo/assignment.json`. The public
GitHub dispatcher chooses the customer; the worker processes that assignment
and does not search or claim from the full queue.

## Queue ownership

There is exactly one global lock:
`private_automation/queue/generation/current-todo/in-progress.json`.
The first worker to add that file with a successful non-forced update owns the
assigned job. Other workers stand down while its fixed 90-minute expiry is in
the future. The lock contains `job_id`, `customer_key`, `worker_id`, UUID
`lock_id`, customer name, worker display name, worker email, `started_at_utc`,
and `expires_at_utc`. Use `null` for account details the runtime does not
expose; never guess them. `worker_id` is a fresh UUID identifying the
invocation that acquired the lock, not a stable runtime/account/GitHub user
identifier. Generate a separate fresh UUID for `lock_id`. Do not block if no
stable account identifier is exposed. For an active-lock resumption, preserve
the lock's existing `worker_id` and `lock_id`; do not mint replacements.

There are no epochs, heartbeat files, periodic renewals, or per-customer
locks. The lock expires 90 minutes after it starts. Expiry is the point at
which another worker may reclaim the same assigned job; it is not proof the
prior process stopped. A worker may replace an expired lock only when the
current inbox and job record still identify that same assigned job. It writes
a fresh lock with a new UUID and commits it to the existing private branch
with a non-forced update. The first replacement update wins; concurrent
workers reread the winning lock. If another unexpired lock won, they stand
down; if the original expired lock remains on the same assignment, they rebuild
from the latest branch head and retry with a fresh lock ID. Never replay a
stale commit. The expired lock is never
reused, extended, or manually deleted. Once replaced, the old `lock_id` no
longer authorizes publication or completion. The public dispatcher leaves an
expired lock and its assignment in place for a worker to reclaim. Lock expiry
only controls worker overlap and reclaim; it does not invalidate already
published work. The verifier accepts evidence while its `job_id` and `lock_id`
still match the current assigned job and current lock, even when that lock has
expired. It rejects the evidence as soon as a worker replaces the lock. The
verifier then marks the job complete and removes the matching lock and inbox
assignment in one non-forced update, so completion safely races with reclaim.

Every run saves its job ID, lock ID, output directory, candidate digests, and
completed phases in `evidence/run-state.json`. A retry by the same account may
resume its unexpired lock when its email matches the lock, or when email is
unavailable and its display name matches. Reuse the exact `lock_id` and
continue from saved work. If the lock expired, acquire a fresh lock ID for the
same still-assigned job, and create a fresh invocation UUID for `worker_id`;
never adopt the old ID or require a runtime account ID. Do not replace a live lock or
start a second invocation in that account while its first invocation is still
running. If a replacement update conflicts, reread the inbox and lock; retry
only if the same expired lock still matches the same assigned job. Other
accounts must stand down while a lock is unexpired.

## Candidate production and publication

Use the assigned `job.row` fields as source data. Generate standalone
`candidate-forty.html`, `candidate-landed.html`, and `candidate-story.html`
using the matching skill templates. The three designs are distinct. Complete
the skill's static and available Chromium checks on the exact final bytes and
record accurate QA status. Informational image-content `UNVERIFIED` does not
by itself block otherwise passing native QA.

After the minimum candidate corrections and checks, publish the three HTML
files together first to the private results path:

`results/<result_slug>/run-<job-id>-lock-<lock-id>/`

Native QA is a repair loop, not a reason to abandon a candidate. If an
executed check identifies a safe, deterministic HTML/CSS defect, make the
narrow repair even when a prior checkpoint or prompt says to preserve the
candidate. Preserve its content and design outside the required fix, record
before/after digests, update the provisional publication under the current
lock, and rerun the required checks against the repaired bytes. For example,
replace literal backslash-plus-`n` separators inside a malformed CSS `:root`
declaration block with actual newlines when computed-style evidence shows the
palette custom properties do not resolve. Do not publish passing evidence or
send a nonce until the corrected exact bytes pass native QA.

This candidate checkpoint is required for a completed production run and must
be attempted immediately after the minimum pre-upload gate, before full
browser QA. If publication still fails after the corrected retry, block only
that ref stage, preserve its exact error, and continue full QA and local
evidence preparation on the frozen HTML. The gate must verify
that the three exact saved HTML files have pairwise-distinct SHA-256 values;
each file has its assigned Forty image-tile, Landed alternating-spotlight, or
Story divided-editorial/gallery structural signature; each uses its own exact
nine-token slot palette; each includes the required HTML5 UP / CC BY 3.0
attribution and modification notice in both HTML and CSS comments; and each
has no unsupported claims, invented contact details, external runtime
dependencies, file-upload controls, or active form submission. A shared or
wrong-template candidate fails the gate even if it renders. Correct and rerun
the gate before upload. Do not publish a provisional checkpoint unless all
three candidates pass. Do not defer the first upload attempt until QA is
complete. A local-only candidate set may be delivered as `PARTIAL`, but it is
not a completed or verifier-ready production run. Make one GitHub blob call
per HTML file, passing the complete runtime-generated base64 directly to the
tool. The action's inline `content` string is the runtime-to-GitHub transfer
channel; it does not need a local-path or file-reference argument. Pass the
exact Python-returned encoded string unchanged as the next tool call's
`content` with `encoding: base64`. This normal tool-argument handoff is
explicitly allowed; no file bridge or extra encoding layer is required. Keep
the payload out of normal user-facing messages. Do not skip a required call
because of a missing path argument or anticipated transfer limitation; act
on actual tool responses. If the action schema lacks `content` or an actual
call returns a payload-size/transfer error, record the exact evidence and use
a supported transfer bridge or authenticated Git Data API client over raw
bytes.

This provisional HTML checkpoint preserves useful work if later evidence
processing is interrupted. Then publish one composite `native-qa.json` and
`manifest.json` to the existing private `temp` branch under:

`evidence/<job-id>/lock-<lock-id>/`

`native-qa.json` retains the verifier-required top-level QA wire format and
contains `source_summary`, `repair_history`, and `run_state_snapshot` sections.
Keep the mutable `run-state.json` checkpoint and readable `index.md` local;
do not create or publish separate `repairs.json`, `run-state.json`, or
`index.md` files. The manifest lists only the composite `native-qa.json` and
excludes itself. After full QA passes, upload those two required files, then
create the evidence tree, commit, and update the existing `temp` ref. If an
upload call fails or returns no blob SHA, correct the request and retry once.
If a real GitHub error persists, mark only that publication stage `BLOCKED`,
preserve its exact response, and continue all remaining safe independent
work. Do not send the nonce yet.

**Failure recovery:** Do not stop based on an anticipated limitation. Make the
required call; if it returns an error or no required response value, correct
and retry once. If it still fails, mark only that stage `BLOCKED`, preserve
the exact response, and continue all remaining safe independent work. A
candidate-upload failure does not excuse skipping full QA or local evidence
preparation. If QA passes and the assignment/lock still authorizes writes,
attempt the independent `temp` evidence commit even if candidate publication
is pending. If evidence upload fails, continue candidate publication. Record
both ref states separately and withhold the nonce until full QA passes and
both private ref updates succeed. If a QA unit remains blocked, finish all
other candidates and independent QA units, deliver the HTML and accurate
partial QA locally, and do not publish a passing manifest or nonce. If the
lock changes or expires, stop production writes but finish local checks and
package already-created files when possible. Hard safety gates still apply:
do not generate/write before the output canary and valid lock, bypass an
explicit account quota, or invent facts. The final report links every saved
deliverable, marks local-only files `PARTIAL`, and gives the exact operation
and response for each incomplete stage. Never claim an upload or verification
that did not occur, and never change job completion or handoff state.

The manifest includes the exact `job_id` and `lock_id`, required evidence file
paths relative to the repository root, byte counts, SHA-256 digests, creation
time, and an expiry exactly seven days later. Do not include the manifest in
its own file list or list optional screenshots. Reuse the existing `temp`
branch; never create per-run branches.

For every file, compute the byte count and SHA-256 needed by QA or the
manifest, base64-encode its bytes, and call GitHub `create_blob` with
`encoding: base64`. Compute the expected Git blob SHA from the same raw bytes
before each call. Accept a returned SHA for the tree only when it matches the
expected SHA; immediately record path, expected SHA, returned SHA, and result
in the run checkpoint. A preview that looks truncated or an argument that is
not echoed is not itself a mismatch. If the SHAs differ, regenerate the payload
from the saved raw file and retry once. If the retry still differs, preserve
both responses, mark only that file blocked, and continue every remaining
required upload and safe task. Do not add a mismatched blob to a tree or read
blobs back. Continue calling `create_blob` for every remaining required file,
even if a different file's corrected retry fails. An explicit error or missing
SHA also gets one corrected retry. Create and publish the complete required
tree only when every required file has a matching SHA; withhold the nonce
unless both complete private ref updates succeed. Never change manifest values
to make an unexpected uploaded blob pass; the manifest must describe the
authoritative saved files. The public verifier independently checks uploaded
bytes against the QA report and manifest. For
payload creation and recovery when an intermediate copy mismatches the saved
file, follow the [exact file-to-blob procedure](../skills/website-poc-generator/references/evidence-contracts.md).
Do not print base64 in chat. Screenshot retention is best-effort and never gates
publication: attempt at most one upload per screenshot, passing
runtime-generated base64 directly as the tool argument without manual
transcription. Put successful optional copies under
`evidence/<job-id>/lock-<lock-id>/optional-screenshots/`, but never list them
in the manifest; the verifier ignores these unlisted files and weekly
retention removes the whole lock folder. If an upload cannot be made or
fails, keep the screenshot local, mark it `local_only` in `native-qa.json`
and `index.md`, and continue without retrying. Screenshot upload status must
not delay or block the required evidence commit or nonce. Keep all
verifier-required candidate results inline in `native-qa.json`; do not move
them to sidecars. After successful private candidate and required evidence
ref updates, send the nonce. The verifier checks the full QA report, every
manifest-listed evidence digest, and exact candidate bytes, then either
completes the job or leaves it incomplete for automatic lock-expiry recovery.
The worker does not perform duplicate remote readback or inspect the Action
run. If candidate publication succeeds but evidence publication is
interrupted, preserve candidates and resume only the missing evidence stage
under the same live lock.

The verifier requires `native-qa.json` to match the exact field names and
structure in the skill's `references/evidence-contracts.md` example. In
particular, each `candidate_results` entry uses lowercase `slot_id` (`forty`,
`landed`, or `story`), `filename`, a `viewports` array of named desktop/tablet/
mobile results, and a `checks` array of `{name, status}` records. Separate
viewport properties, `final_filename`, or `required_check_ids` are not
substitutes. Before uploading evidence or sending the nonce, parse the saved
JSON and perform the documented shape gate against the frozen candidate
files. Keep the complete report inline in `native-qa.json`; do not replace
candidate results with sidecars.

Only after both private publications succeed, update only
`git-content:worker-evidence-ready/signal.json` on its existing branch with a
fresh random nonce. The public signal contains no business, job, worker,
candidate, or evidence details. If any private publication is incomplete or
uncertain, withhold the nonce and preserve the checkpoint.

The worker stops after the nonce push. It does not inspect GitHub Action runs,
mark the queue job complete, remove the lock, promote, deploy, or perform
content-post handoff. The public verifier validates the current lock, the
seven-day evidence manifest, all evidence hashes, native QA, and exact bytes of
the three candidates. It then completes the job and removes the matching lock
and assignment. Successful verification triggers the public dispatcher to
publish the next eligible job. The content-post batch workflow stages the
three verified candidates together on `content-post/main` and maintains the
shared `todo-current` inbox.

## Simulation

A local-only simulation uses the private simulation schema and a reachable,
non-customer business website. It writes only to a fresh local output folder,
requires `native_qa_status: PASS`, and verifies all three candidate digests.
It does not acquire the production lock, read or change production jobs, write
to either repository, update the public signal, or touch content-post.

## Scheduled worker task

Each worker account runs the task at its staggered daily time. Before reading
the inbox, acquiring a lock, or doing other production work, fetch the latest
branch-head copies of this contract, the public skill, and
`STAGGERED_DAILY_WORKER_TASK.md` from `git-content:chatgpt-worker`; follow those
copies rather than cached or saved text. Then inspect the current inbox and
global lock, and process at most one assignment. If the inbox is empty or
another worker owns the lock, stop without writing. See
[`STAGGERED_DAILY_WORKER_TASK.md`](STAGGERED_DAILY_WORKER_TASK.md) for the
account task instructions.
