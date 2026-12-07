# ChatGPT website generation queue

This public repository contains the dispatcher and verifier for the private
generation queue. Customer records and candidate/evidence files stay in
`git-content-private`; only a random nonce is pushed to the public
`worker-evidence-ready` branch.

## Queue model

`git-content-private:chatgpt-worker` stores source jobs under
`private_automation/queue/jobs/` and generation records under
`private_automation/queue/generation/jobs/`. The public high-site poller
imports eligible source records. The dispatcher runs hourly and after
successful evidence verification. It publishes at most one assigned job in
`current-todo/assignment.json`.

Workers serialize through one global
`current-todo/in-progress.json` lock. A worker creates that file with a random
`lock_id` and a 90-minute expiry using a non-forced update to the existing
private branch. It also records the customer name and worker account display
name/email when available. The same account can resume its own live lock using
that exact `lock_id`; a different account stands down while it is unexpired.
After expiry, any worker may atomically replace the lock for the same
still-assigned job, using a new UUID `lock_id` and a non-forced update.
Concurrent attempts race on the private branch; the first update wins and the
others reread the winning lock. The dispatcher leaves expired locks and
assignments in place. No per-customer locks, claim epochs, heartbeat files, or
periodic renewals exist. A verified completion removes the lock and assignment
with the completed job update.

The record schemas are in the private repository at
`private_automation/queue/generation/schemas/`. The worker-facing behavior is
documented in [`GENERATION_WORKER_CONTRACT.md`](GENERATION_WORKER_CONTRACT.md)
and [`STAGGERED_DAILY_WORKER_TASK.md`](STAGGERED_DAILY_WORKER_TASK.md).

## Public Actions

- `generation-queue-dispatch.yml` imports opted-in work, preserves the current
  inbox when a lock exists (including an expired reclaimable lock), and assigns
  at most one queued customer when the inbox and lock are empty.
- `purge-private-worker-evidence.yml` verifies nonce-triggered evidence and
  candidate publication, completes the job, clears the active lock/inbox, and
  purges expired evidence weekly from the existing private `temp` branch.
- `content-post-batch-dispatcher.yml` stages verified Forty, Landed, and Story
  HTML together on `content-post/main`, then reconciles the shared batch inbox.
  It runs after verified job completion and hourly as a recovery check.
- `chatgpt-worker-high-poll.yml` adds eligible High leads to the private source
  queue; the dispatcher then makes one assignment available.

Actions use `PRIVATE_RESULTS_TOKEN` for the private queue/results repository
and `CONTENT_POST_DISPATCH_TOKEN` to stage complete batches on `content-post/main`.
Do not add Actions to the private repository.

## Local queue operations

These commands use an authenticated local Git checkout and are intended for
queue maintenance or development. Production ChatGPT workers acquire their
lock through the connected GitHub integration, not by choosing a job locally.

```sh
python chatgpt_worker/scripts/queue_manager.py reconcile-intake
python chatgpt_worker/scripts/queue_manager.py dispatch-next
python chatgpt_worker/scripts/queue_manager.py list
python chatgpt_worker/scripts/queue_manager.py acquire-lock --job-id JOB_UUID --worker-id WORKER_UUID
```

The worker publishes the three candidates first to
`results/<result_slug>/run-<job-id>-lock-<lock-id>/`, then the complete
seven-day evidence package to `temp` under
`evidence/<job-id>/lock-<lock-id>/`. The public verifier checks the same
current lock, every evidence digest, native QA, and candidate bytes before
completing the job. Workers may replace only expired locks using a fresh lock
ID. Lock expiry does not block verification while the exact lock ID remains
current; a replacement lock fences the older package. The verifier removes the
current lock after successful completion.

The weekly retention Action rewrites only the dedicated `temp` branch to prune
expired evidence. This removes expired data from reachable branch history;
GitHub may retain unreachable objects until its garbage collection runs.

## Content-post handoff

After verification, `handoff_content_post.py --all-pending` stages immutable
Forty, Landed, and Story HTML plus one assignment under
`sites/<site-slug>/queue/<batch-id>/` on `content-post/main`. It reserves one
stable numeric-numeric batch ID, verifies exact bytes and metadata, then marks
the generation job `handed_off`. The dispatcher places one complete batch in
`todo-current` for a scheduled Phase 2 worker; the private content-post
promotion workflow handles completed revisions.

## High-site intake and local simulation

The hourly high-site poller queues eligible leads; the hourly dispatcher
assigns them in order. A local-only simulation follows the private simulation
README and schema and must never acquire the production lock or modify queue,
candidate, evidence, signal, or content-post state.
