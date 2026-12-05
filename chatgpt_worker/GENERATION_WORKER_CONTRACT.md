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
expose; never guess them.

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
expired lock and its assignment in place for a worker to reclaim. The verifier
checks the live `job_id` and `lock_id`, then marks the job complete and removes
the matching lock and inbox assignment in one update.

Every run saves its job ID, lock ID, output directory, candidate digests, and
completed phases in `evidence/run-state.json`. A retry by the same account may
resume its unexpired lock when its email matches the lock, or when email is
unavailable and its display name matches. Reuse the exact `lock_id` and
continue from saved work. If the lock expired, acquire a fresh lock ID for the
same still-assigned job; never adopt the old ID. Do not replace a live lock or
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

This provisional HTML checkpoint preserves useful work if later evidence
processing is interrupted. Then publish the candidate-matched QA and text
evidence, plus any binary evidence the GitHub integration can transfer
exactly, and `manifest.json` to the existing private `temp` branch under:

`evidence/<job-id>/lock-<lock-id>/`

The manifest includes the exact `job_id` and `lock_id`, payload file paths
relative to the repository root, byte counts, SHA-256 digests, creation time,
and an expiry exactly seven days later. Do not include the manifest in its own
file list. Reuse the existing `temp` branch; never create per-run branches.

Use exact-byte publication. Read each runtime file as bytes, base64-encode in
the runtime, decode locally and confirm byte equality, then pass the encoded
value directly to GitHub `create_blob` with `encoding: base64`. Verify returned
Git blob IDs, committed tree entries, byte sizes, and the non-forced update of
the existing ref. On a blob-ID mismatch, checkpoint `retry_pending`, rebuild
the request from the saved bytes, and perform one corrected retry before
reporting failure. Do not repeat an unchanged request or switch to lossy text
writes. If a screenshot cannot be passed exactly to the GitHub operation
after the retry, keep it local and mark it `local_only` in `native-qa.json` and
`index.md`; omit it from the manifest. The verifier validates every
manifest-listed file and requires a matching passing `native-qa.json`, but
does not require screenshot files. Publish the remaining candidate-matched QA
and text evidence so this optional binary artifact cannot block completion.
Keep `native-qa.json` compact enough for the GitHub tool argument. Do not
stop based on character count alone. Minify without dropping fields. If the
full report cannot be placed into one tool call without truncation or unsafe
manual relay, proactively split detailed per-candidate checks into
manifest-listed `qa-forty.json`, `qa-landed.json`, and `qa-story.json`
sidecars; do not wait for an explicit tool rejection. If a sidecar is still
too large to pass safely, split it by check group. Keep the summary's
identity, passing status, candidate digests, and sidecar paths, and preserve
all QA data across the files.
If candidate publication succeeds but evidence publication is interrupted,
preserve the candidates and resume only the missing evidence stage from the
same live lock.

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
publish the next eligible job. The existing public content-post workflow
handles the three-slot handoff.

## Simulation

A local-only simulation uses the private simulation schema and a reachable,
non-customer business website. It writes only to a fresh local output folder,
requires `native_qa_status: PASS`, and verifies all three candidate digests.
It does not acquire the production lock, read or change production jobs, write
to either repository, update the public signal, or touch content-post.

## Scheduled worker task

Each worker account runs the task at its staggered daily time. On each run,
fetch the latest public skill and this contract, inspect the current inbox and
global lock, and process at most one assignment. If the inbox is empty or
another worker owns the lock, stop without writing. See
[`STAGGERED_DAILY_WORKER_TASK.md`](STAGGERED_DAILY_WORKER_TASK.md) for the
account task instructions.
