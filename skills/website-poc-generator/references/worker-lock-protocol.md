# Queue ownership: single in-progress lock

This is the simplified queue protocol. It becomes active only when the live
assignment advertises `lock_protocol: "in-progress-file-v1"`. Do not infer
that the dispatcher has migrated from a missing heartbeat or from a worker
prompt.

Until the dispatcher and private queue schema publish that marker, assignments
that contain `claim_epoch` use the legacy protocol in
[`worker-github-preflight.md`](worker-github-preflight.md). Do not mix the two
protocols. In particular, do not stop heartbeating a legacy assignment.

## Start one job

The dispatcher places one eligible customer in
`private_automation/queue/generation/current-todo/assignment.json`. The single
global lock is
`private_automation/queue/generation/current-todo/in-progress.json`; do not
create per-customer lock files. Its record contains:

- `schema_version`
- `job_id` and `customer_key`
- `worker_id` and a random `lock_id`
- `started_at_utc` and fixed `expires_at_utc`

Read the live assignment and lock once at startup. If an unexpired lock exists
for any job, stand down; only one customer may be processed at a time. If there
is no lock, create the file with one non-forced update to the existing private
branch. That update is the acquisition point. If it conflicts, reread the lock
and assignment; do not rebase a competing lock write over another worker's
lock. Save the lock ID with the run checkpoint and reuse it when continuing
that same job.

There are no claim epochs or periodic heartbeat writes in this protocol. The
start timestamp and fixed expiry are sufficient for normal ownership. The
worker may continue through ordinary tool retries without rereading every
contract or repeating synthetic publication probes. It must still perform the
skill's required candidate QA and verify the exact bytes it publishes.

## Finish or recover

Publish candidates and evidence only under the job and lock ID assigned to
this run. Send the public nonce only after native QA passes and the private
candidate and evidence commits are confirmed. The public verifier checks that
the submitted lock ID still matches `in-progress.json`; only after successful
verification does the dispatcher mark the job complete, remove the lock, and
advance the inbox. A worker must not remove the lock or mark the job complete
directly.

If the worker stops without finishing, the dispatcher may reclaim the lock
only after `expires_at_utc`. It then clears the stale lock and makes the same
job available again. A late run with an expired lock ID cannot complete or
advance the queue. Do not extend the fixed expiry or delete another run's lock
from a worker.

An expired lock must be long enough to cover the maximum allowed worker run.
The dispatcher owns the expiry duration and stale-lock recovery policy; the
worker does not choose a shorter timeout to make the queue advance sooner.
