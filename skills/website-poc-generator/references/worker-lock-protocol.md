# Single in-progress lock

The private queue has one inbox and one global lock:

- Inbox: `private_automation/queue/generation/current-todo/assignment.json`
- Lock: `private_automation/queue/generation/current-todo/in-progress.json`

The public GitHub dispatcher chooses the next queued customer and writes the
inbox. A worker handles only that assignment. The first worker that commits an
`in-progress.json` lock to the existing private `chatgpt-worker` branch owns the
job; competing non-forced updates lose and must stand down.

The lock contains `job_id`, `customer_key`, customer name, `worker_id`, worker
display name and email, a random UUID `lock_id`, `started_at_utc`, and a fixed
`expires_at_utc`. `worker_id` is the UUID of the worker invocation that
acquires this lock; it is not a stable runtime, account, or GitHub user ID.
Generate a fresh UUID for `worker_id` and a separate fresh UUID for `lock_id`
when creating or reclaiming a lock. Do not block if the runtime exposes no
stable account identifier. Store account display name and email separately,
using `null` for either value the runtime does not expose; never guess them.
Save the invocation UUID and lock UUID in `evidence/run-state.json` before
generation. A retry by the same account may resume its unexpired lock when its
email matches, or when email is unavailable and its display name matches.
Resume using the existing lock unchanged, including its original `worker_id`
and `lock_id`; do not mint replacements for an active lock. Never rewrite or
remove a live lock, and never start overlapping work in the same account.
Other accounts stand down while the lock is unexpired.

There are no claim epochs, heartbeats, lease-renewal files, or per-customer
locks. The lock expires 90 minutes after it starts. This is a hard processing
limit, not proof the old process stopped. If it is expired and the live
assignment and job record still identify that same job as `assigned`, any
worker may reclaim it by replacing the lock with a fresh UUID and a new
90-minute expiry. Commit the replacement to the existing private branch using
a non-forced update. That branch update is the atomic winner selection: if
another worker or the dispatcher advances the branch first, reread the live
assignment and lock, then continue only if the new lock matches this worker;
otherwise stand down. Never reuse or manually delete an expired lock. Once the
replacement is committed, the old lock ID immediately loses publication and
completion authority. Do not wait for operator confirmation that the prior
process stopped: successful lock replacement is the fencing event, and the
prior invocation must stop publishing. The dispatcher leaves an expired lock
and assignment in place so a worker can reclaim directly. A worker must stop
publishing as soon as its own lock is no longer current.

## Worker steps

1. Read the live assignment and job record. If there is no `assigned` job, do
   nothing. Do not choose from the full queue.
2. Read `in-progress.json`. If an unexpired lock matches this job and the
   worker email matches this account (or the display name matches when email is
   unavailable), resume with that exact `lock_id`. Do not rewrite it or start
   overlapping work in this account. If another account owns an unexpired
   lock, stand down. If an expired lock exists, verify that it names this same
   still-assigned job, create a replacement with fresh UUIDs for both
   `worker_id` (this invocation) and `lock_id` (different from the expired
   lock ID), and commit it with a non-forced update. If no lock exists, create
   the initial lock with fresh UUIDs for `worker_id` and `lock_id`. Never
   derive `worker_id` from an unavailable account identifier. In either case,
   the successful compare-and-swap is the acquisition point. If the update conflicts, reread
   the inbox and lock. If another unexpired lock won, stand down. If the same
   expired lock remains for the same assigned job, rebuild the commit from the
   latest branch head with a fresh lock ID and retry; never replay a stale
   commit unchanged.
4. Generate all three candidates, save and re-read their exact bytes, then run
   the minimum pre-upload gate defined in the skill. Upload the three HTML
   candidates to `results/<result_slug>/run-<job-id>-lock-<lock-id>/` as soon
   as that gate passes; full browser QA is the next phase. This provisional
   checkpoint preserves useful HTML if a later QA, evidence, or tool call is
   interrupted. It is not a passing QA result. Continue full QA from saved
   bytes, checkpointing each candidate and viewport/check group. Before each
   publication stage and the public nonce, confirm that the live assignment
   and unexpired lock still contain this exact job ID and lock ID. If the lock
   has expired or changed, stop publishing.
5. Publish the complete seven-day evidence manifest and files to the existing
   private `temp` branch under `evidence/<job-id>/lock-<lock-id>/`.
6. After both private commits succeed, update only the public
   `worker-evidence-ready/signal.json` with a fresh random nonce. Then stop.
   Do not inspect Actions, complete the job, remove the lock, or perform slot
   handoff.

For Git Data API uploads, follow [the evidence contract's exact file-to-blob procedure](evidence-contracts.md). Encode the exact saved file bytes directly as base64 and pass that value to `create_blob` with `encoding: base64`. Compare the returned blob SHA with the locally computed expected Git blob SHA before adding it to a tree; do not read successful blobs back. A local base64 decode-and-compare may be used as an optional sanity check, but is not a publication gate. If the returned SHA differs, regenerate the payload from the saved raw file, recompute and confirm its expected Git blob SHA, and retry that call once. A matching returned Git blob SHA is the authoritative end-to-end byte-integrity check. If an explicit error, missing SHA, or mismatch persists, mark only that file blocked, preserve the exact responses, and continue the remaining safe work without committing an incomplete required set. The public verifier independently checks committed bytes against QA/manifest SHA-256. Never put customer data in public commits or logs.

## Dispatcher and verifier

The hourly public dispatcher first checks `in-progress.json`. Any lock keeps
the current inbox unchanged. If the lock is expired, the dispatcher reports it
as reclaimable and leaves the lock, assignment, and assigned job unchanged; a
worker can replace it directly. If no lock and no assignment exist, the
dispatcher assigns one job. A pending assignment remains in the inbox until a
worker acquires or reclaims the global lock.

The public evidence verifier accepts a manifest when its `job_id` and `lock_id`
match the current assigned job and the exact lock still in the inbox. Lock
expiry alone does not block verification: expiry controls worker overlap and
reclaim, while the verifier validates already-published work. If a worker has
replaced the lock, the old lock ID no longer matches and its package is rejected.
The verifier checks all manifest digests, passing native QA, and all three
candidate bytes. It then marks the job complete and removes the matching lock
and assignment in one non-forced private-branch update. That ref update races
safely with lock reclaim: whichever update reaches the branch first determines
the current state, and the loser rereads before retrying. Successful
verification triggers the dispatcher to publish the next assignment. The
content-post batch Action stages the three verified candidates together on
`content-post/main` and maintains the shared `todo-current` inbox.
