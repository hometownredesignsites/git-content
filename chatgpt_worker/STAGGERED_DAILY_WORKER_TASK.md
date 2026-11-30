# Staggered daily generation task

Create one daily ChatGPT Scheduled task in each worker account, assigning each
account a different time across the day. Connect the GitHub app to
`hometownredesignsites/git-content-private` with access to `chatgpt-worker` and
`temp`, and to the public `hometownredesignsites/git-content` repository's
`worker-evidence-ready` branch. Keep each task in its existing unlocked worker
chat so it can use the installed `website-poc-generator` skill and connected
GitHub app.

The public dispatcher checks the queue hourly and publishes at most one active
assignment to `current-todo`; successful verification also triggers it
immediately to publish the next assignment. Any worker account may pick it up.
The first account to start wins by writing a fresh heartbeat; other accounts
must stand down while that heartbeat is fresh. The assignment has a 36-hour
pickup lease, then a 60-minute lease renewed by GitHub Actions after the worker
starts.

## Task instructions

On every daily run:

1. Read `private_automation/queue/generation/current-todo/assignment.json` from
   `git-content-private:chatgpt-worker`. If the file is absent, or its status
   is not `assigned`, do nothing and report `no assignment`.
2. Process only the assigned job. Use its exact job ID, claim epoch, worker ID,
   source row, result slug, and lease expiry. Never claim or select another
   customer. If the lease has expired or the assignment identity changes, stop
   without publishing.
3. Read the heartbeat mailbox. If it already has a fresh pulse for this same
   assignment, another account or invocation is active; do nothing. If a prior
   pulse is stale but the lease has not expired, do not take over; wait for the
   dispatcher to recover it with a new epoch. Otherwise write
   `private_automation/queue/generation/current-todo/heartbeat.json` with
   schema version 1, the exact job ID, claim epoch, worker ID, and a fresh UTC
   timestamp before generation and at least every 15 minutes while working.
   If creating or updating the pulse conflicts, reread it; stop if a fresh
   pulse now exists. The public GitHub heartbeat Action validates the pulse
   and renews the lease. Do not update the job record or assignment directly.
4. Invoke `$website-poc-generator` using the assigned company and website. Save
   the three candidates and full QA evidence locally. If the skill is not
   installed in this ChatGPT account, read and follow
   `skills/website-poc-generator/SKILL.md` from the public
   `git-content:chatgpt-worker` branch. Publish only if all three candidates
   pass native QA.
5. Upload the three candidate HTML files to the assigned private
   `results/<result_slug>/run-<job-id>-epoch-<claim-epoch>/` path. Upload full
   QA evidence plus a manifest expiring exactly seven days later to the
   existing `git-content-private:temp` branch under
   `evidence/<job-id>/epoch-<claim-epoch>/`.
6. After both uploads report success, update only `signal.json` on the existing
   public `worker-evidence-ready` branch with a new random nonce. Include no
   business, job, or worker details and no candidate/evidence files in that
   public signal commit.
7. Stop after the upload and signal operations succeed. Do not inspect Actions,
   read remote files back, mark the job completed, change the assignment,
   perform slot handoff, promote, or deploy. Public Actions verify the uploaded
   bytes and complete the job. Successful verification triggers the dispatcher
   to make the next eligible customer available in `current-todo`. The existing
   content-post workflow handles slot handoff.

If there is an assignment but any required upload operation is unavailable,
report the exact failed operation and do not claim success. Never process more
than one customer in a run. Keep customer data out of public commits and logs.
