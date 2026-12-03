# ChatGPT worker queue core

## Automatic worker handoff

The public `.github/workflows/generation-queue-dispatch.yml` runs hourly as a
recovery/backstop and immediately after a successful evidence-verifier run. It
recovers expired leases, then atomically claims at most one eligible customer
and writes the assignment to the private
`private_automation/queue/generation/current-todo/assignment.json` inbox. This
file is the worker-facing equivalent of the content-post `todo-today` folder;
the generation queue remains the source of truth. One active assignment is
allowed globally, and the customer key prevents a completed customer from
being queued again under a duplicate job.

Each worker account runs one daily ChatGPT Scheduled task at its assigned,
staggered time. The array of accounts checks the same private assignment inbox;
the first worker to start writes the matching heartbeat, and other invocations
stand down while that pulse is fresh. A dispatched assignment has a 36-hour
pickup lease so it can wait for a worker's next daily slot. A matching mailbox
heartbeat starts the active lease. The worker writes
`current-todo/heartbeat.json` at least every 15 minutes while working. The
public `.github/workflows/generation-lease-heartbeat.yml` consumes fresh pulses
and renews the claim only when job ID, epoch, worker ID, and lease all match.
The dispatcher also treats the newest matching mailbox pulse as authoritative
for inactivity: after 60 minutes without a newer pulse, its next hourly run
expires the old claim even if the stored pickup lease is later. It preserves
attempt history, clears the stale heartbeat, and claims the same job with a
higher epoch. Invocation IDs are diagnostic only; old IDs never prevent a
reclaim after the 60-minute heartbeat window.
The verifier Action owns remote byte verification and queue completion; after
successful completion it triggers the dispatcher to assign the next eligible
customer. The worker does not inspect Action runs or mark the job completed
itself. Use a different daily time for each account so the worker array is
staggered across the day.

Use [`STAGGERED_DAILY_WORKER_TASK.md`](STAGGERED_DAILY_WORKER_TASK.md) as the
task body for each account, scheduling each account at its own daily time.

This branch contains the queue state implementation and the worker-to-skill handoff contract. The private production job contract is in `git-content-private:chatgpt-worker` at `private_automation/queue/generation/schemas/job.schema.json`. The test-only input contract is in `private_automation/queue/generation/simulation/job.schema.json` and is not imported by queue reconciliation.

## Reconcile locally

The reconciler imports only source records explicitly marked `provider: "chatgpt-worker"`. Legacy `chatgpt` and other provider jobs are ignored. Existing generation job IDs are preserved, so repeated scans do not create duplicates.

```sh
python chatgpt_worker/scripts/reconcile_queue.py `
  --source-jobs <private-main>/private_automation/queue/jobs `
  --generation-jobs <private-chatgpt-worker>/private_automation/queue/generation/jobs
```

The command is dry-run by default. Add `--apply` to write new per-job JSON records into a local private checkout. It does not push, schedule Actions, connect external workers, or touch `content-post`.

## State transitions

`queue.py` provides idempotent import, claim, heartbeat, expiry/requeue, and completion functions. A dispatched claim starts with a 36-hour pickup lease. A matching mailbox heartbeat starts a 60-minute active inactivity window; a later matching pulse refreshes that window. The dispatcher expires a claim when either its active heartbeat window or its pickup lease has elapsed. Expiry preserves the job and attempt history, clears the old claim and stale heartbeat, and allows a new claim with a higher `claim_epoch`. Invocation IDs do not affect expiry. New claims contain no token material. Completion requires a `PASS` record for exactly the three named candidates with byte counts and SHA-256 values.

`git_store.py` adds the local Git-backed persistence adapter. Each update uses a fresh clone of the private branch, changes only the target job record, and pushes a fast-forward commit. Git rejects a stale competing push; the store rereads the newest branch and recomputes the transition with bounded retries. A rejected push with no remote-head change is treated as an operational error. This implementation supports local operation and tests; the production ChatGPT scheduled worker must use its GitHub integration with equivalent conflict detection and claim fencing, not assume a local Git credential helper is available.

## Local/manual queue operations

These commands are for an operator with an authenticated local Git checkout.
Production assignment and heartbeat processing use the scheduled public
Actions described above; a ChatGPT worker must not run these commands itself.

`queue_manager.py` connects the private store to manual operations. Set `GIT_CONTENT_PRIVATE_REMOTE` if the remote URL differs from the default, and authenticate with the configured Git credential helper.

```sh
python chatgpt_worker/scripts/queue_manager.py reconcile-intake
python chatgpt_worker/scripts/queue_manager.py list
python chatgpt_worker/scripts/queue_manager.py claim-next --worker-id operator-1
```

`claim-next` writes the claim and `current-todo/assignment.json` in one fast-forward compare-and-swap push. The successful Git push is the claim point. `worker_id` is an audit label and mismatch guard, not a secret or authentication factor. If a worker is interrupted, an operator can run `release-claim` only after confirming that worker has stopped; this requeues the same job and the next claim uses a higher epoch. Otherwise, leave the claim for lease expiry and run `recover-expired`. The returned job contains customer details and must be handled as private data.

```sh
python chatgpt_worker/scripts/queue_manager.py heartbeat --job-id JOB_UUID --claim-epoch EPOCH_NUMBER --worker-id INVOCATION_ID
python chatgpt_worker/scripts/queue_manager.py heartbeat-loop --job-id JOB_UUID --claim-epoch EPOCH_NUMBER --worker-id INVOCATION_ID
python chatgpt_worker/scripts/queue_manager.py complete --job-id JOB_UUID --claim-epoch EPOCH_NUMBER --worker-id INVOCATION_ID --result-json result-record.json
python chatgpt_worker/scripts/queue_manager.py recover-expired
python chatgpt_worker/scripts/queue_manager.py release-claim --job-id JOB_UUID --claim-epoch EPOCH_NUMBER --worker-id DISPATCH_WORKER_ID --reason "worker stopped before publication" --confirm-worker-stopped
```

`heartbeat-loop` is available only for local/manual operations. In production,
the ChatGPT task writes the current-todo heartbeat mailbox and the public
15-minute GitHub Action applies the fenced lease renewal.

Completion verifies exact candidate byte counts and SHA-256 values before recording the result. Candidate HTML is stored under the private `chatgpt-worker` results path; full QA evidence is staged on the single existing private `temp` branch with a seven-day manifest. Reuse `temp` for every run; do not create per-run or test branches. After the uploads succeed, the worker updates only `signal.json` on the public `git-content:worker-evidence-ready` branch with a fresh random nonce, then stops. The public verifier checks manifests against current live claims, verifies candidate and evidence bytes, and completes the job. The worker does not read back remote files, inspect Action runs, or update completion state. No repository-dispatch operation is required, and no candidate/evidence content goes on the public signal branch. A weekly public workflow prunes expired temp entries by rebuilding only that branch's reachable history. GitHub may retain unreachable Git objects after a rewrite. The production scheduled worker uses its GitHub integration for fenced writes and artifact publication: the worker base64-encodes each file's exact bytes in its runtime and passes the value directly to the GitHub `create_blob` operation. It must not publish customer evidence as a public Actions artifact. The local `scripts/publish_result.py` predates this split-storage contract and must not be used for production publication.

After the evidence verifier succeeds, the public `git-content` workflow `.github/workflows/content-post-slot-orchestrator.yml` runs `scripts/handoff_content_post.py --all-pending`. Its existing hourly schedule remains as a backstop. The public Actions runner uses `PRIVATE_RESULTS_TOKEN` to read and update the private generation queue and `CONTENT_POST_DISPATCH_TOKEN` to write the three private slot branches. The handoff reserves one stable numeric-numeric batch ID before any slot write, stages immutable snapshots, fetches each remote branch for exact-byte and metadata readback, and marks the job `handed_off` only after all three checks pass. A failed partial handoff remains pending and is retried idempotently on the next verifier-triggered or hourly run. Keep this workflow in public `git-content`; do not add GitHub Actions workflows to either private repository. Neither the handoff nor the existing orchestrator writes `content-post/main` or its ledger; the orchestrator continues to discover complete snapshots and update the ledger.

For local/manual Git environments only:

```sh
python chatgpt_worker/scripts/publish_result.py --job-id JOB_UUID --claim-epoch EPOCH_NUMBER --worker-id INVOCATION_ID --skill-output <skill-output-folder>
python chatgpt_worker/scripts/handoff_content_post.py --job-id JOB_UUID
```

The content-post `site_slug` uses the existing host-based rule from the previous publisher, while the private result path uses the queue's `result_slug`. The manual handoff command uses the local Git credential helper; the public Action supplies repository-scoped tokens through process environment and does not write tokens into repository config.

## Generator handoff and safe simulation

[`GENERATION_WORKER_CONTRACT.md`](GENERATION_WORKER_CONTRACT.md) maps a claimed private job to the `website-poc-generator` skill and defines the exact deliverable and QA record expected by queue completion. A simulation uses the private simulation schema, a reachable non-customer business URL, and a local-only output directory. It must not reconcile or claim the production queue, dispatch the legacy Action, write candidate files to either repository, or modify `content-post`. Require `native_qa_status: PASS` and verify the three final file digests before considering the generator simulation successful.

The simulation checks skill execution and QA only. It does not validate production artifact publication or the High-site poller. Content-post staging is handled separately by the public hourly Actions workflow described above.

## High-site intake poller

The workflow [`.github/workflows/chatgpt-worker-high-poll.yml`](../.github/workflows/chatgpt-worker-high-poll.yml) runs hourly at minute 7 UTC and can also be started manually. Each scheduled poll queues up to 24 eligible High leads from the lead-operations `git-chatgpt` branch, then applies the confidence, delivery-ready exception, score-ordering, and worker-queue duplicate rules. Existing legacy previews and candidate runs do not affect eligibility: this queue represents the initial candidate-generation phase. It checks the `chatgpt-worker` source and generation queues for duplicates, then writes source job records only to `git-content-private:chatgpt-worker`. Manual runs default to one lead unless an explicit limit is supplied.

The poller calls the Git-backed `reconcile-intake` operation, so a successful run leaves the new jobs claimable in the generation queue. The generation dispatcher runs at minute 23 UTC, after the poller, and assigns at most one active customer globally; the rest wait in the private queue until that assignment completes or its lease expires. If intake persisted but reconciliation failed, rerunning safely reconciles the source records without creating duplicates. This workflow does not invoke the legacy candidate generator.

Run the local tests with:

```sh
python -m unittest discover -s chatgpt_worker/tests -v
```

The public-only workflow [`.github/workflows/test-worker-claim-lifecycle.yml`](../.github/workflows/test-worker-claim-lifecycle.yml) can be run manually from the `chatgpt-worker` branch. It stores a synthetic lifecycle package on the existing private `temp` branch, verifies its seven-day manifest and exact readback, and attempts a stale sibling update. It does not touch production queue records, candidate results, or slot branches, and it creates no branches.
