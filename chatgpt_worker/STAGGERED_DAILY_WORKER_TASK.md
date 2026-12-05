# Staggered ChatGPT worker task

Each worker account runs this daily at its staggered time. The public GitHub
dispatcher publishes the next eligible customer into the private
`current-todo/assignment.json` inbox hourly and immediately after successful
verification. Workers never poll the full queue or choose a customer.

## Every run

1. Fetch the current `website-poc-generator` skill and this contract from
   `hometownredesignsites/git-content:chatgpt-worker`. Read the live private
   queue README and schemas from `hometownredesignsites/git-content-private:
   chatgpt-worker`.
2. Read `private_automation/queue/generation/current-todo/assignment.json`.
   If it is missing or not `assigned`, report `no assignment` and stop.
3. Read `current-todo/in-progress.json`. If an unexpired lock exists for the
   same job and its worker email matches this account (or, when email is
   unavailable, its display name matches), resume with that exact `lock_id`.
   Do not rewrite the lock or start overlapping work in this account. If the
   lock belongs to another account, stand down. If no lock exists, create one
   with a fresh UUID `lock_id`, invocation ID, customer name, worker display
   name/email (use `null` when unavailable), start time, and 90-minute expiry.
   Commit it to the existing private branch with a non-forced update. If another
   update wins, reread and stand down.
4. Process only the assigned job. Do not claim another job or edit queue/job
   completion state.
5. Follow the skill to create Forty, Landed, and Story, run static and
   available Chromium QA, and preserve exact HTML bytes. Upload all three HTML
   files first to the private results path:
   `results/<result_slug>/run-<job-id>-lock-<lock-id>/`.
6. Publish the full evidence package and seven-day manifest to the existing
   private `temp` branch at `evidence/<job-id>/lock-<lock-id>/`. Use exact-byte
   base64 Git blobs, verify blob IDs, tree entries, byte sizes, and the
   non-forced ref update. Do not create branches.
7. After both private uploads succeed, update only
   `git-content:worker-evidence-ready/signal.json` with a fresh random nonce.
   Stop after that push. The public Actions verifier checks the package,
   completes the job, removes the matching lock and assignment, and triggers
   the next dispatch. The existing content-post workflow handles slot handoff.

## Resume and interruption

Save the live job ID, lock ID, output path, candidate hashes, and completed
phases in `evidence/run-state.json`. A retry by the same account may continue
its live lock using the same `lock_id`. If the lock expires, the dispatcher
removes it and returns the job to the queue; reread the new inbox and use the
new lock for the new run. Stop publishing as soon as the current lock is no
longer live; the 90-minute expiry is a hard processing limit.

If a transient tool interruption occurs, preserve finished work and continue
from the checkpoint. Publish the HTML candidates before the larger evidence
package. Never send the public nonce until both private publication commits
succeed and native QA is `PASS`. Do not read Action runs, complete the job,
clear the lock, promote, deploy, or run content-post handoff from the worker.
