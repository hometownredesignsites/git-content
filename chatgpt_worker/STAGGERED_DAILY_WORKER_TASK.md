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
3. Read the heartbeat mailbox. For an ordinary scheduled invocation, a fresh
   pulse for this assignment means another account or invocation may be active;
   do nothing. For an explicitly authorized recovery after the prior process
   stopped, its last pulse may still be fresh; that pulse does not prevent
   recovery when the operator confirms the prior process is stopped and no
   other worker is active. A stale pulse is not, by itself, proof that the
   claim expired or was rejected. Continue recovery only when the live
   assignment and job still match the same job ID, claim epoch, and worker ID,
   the claim lease is unexpired, and no other worker is active. Inspect remote
   candidate, evidence, and signal state before resuming. If all three expected
   HTML files exist at the exact assigned result path, fetch, rehash, and rerun
   QA against those exact bytes; never overwrite or republish them. If the
   complete candidate set exists without evidence or signal, publish only the
   missing evidence. If candidates and a complete, matching evidence package
   exist without a signal, send only the missing signal. Stop for operator
   reconciliation if candidate/evidence bytes are partial or mismatched, the
   signal outcome is uncertain, or the job already has a result. If no reusable
   remote candidate set exists, use verified local/attached artifacts or start
   a fresh local run under the same assignment. Then write
   `private_automation/queue/generation/current-todo/heartbeat.json` with
   schema version 1, those exact claim identifiers, and a fresh UTC timestamp
   before generation and at least every 15 minutes while working. This fresh
   mailbox pulse is the fenced renewal request; the public GitHub heartbeat
   Action applies it to the job and renews the lease. Do not wait for an old
   heartbeat timestamp to become fresh, and do not update the job record or
   assignment directly. If the assignment changed, the claim lease expired,
   another worker may still be active, or the pulse is rejected/superseded,
   stop without publishing. If creating or updating the pulse conflicts,
   reread the assignment and mailbox; stop if a competing fresh pulse exists.
4. Before invoking the skill, if this persistent worker task chat lacks a
   passing preflight for the current GitHub integration, run the synthetic
   binary upload/readback check in
   `skills/website-poc-generator/references/worker-github-preflight.md`. Use a
   64 KiB synthetic binary payload. A new chat without a passing result, a new
   account, or changed GitHub integration must run its own check. If that check
   fails, do not spend the production assignment on generation; report the
   exact transfer blocker.
   For a normal assignment, invoke `$website-poc-generator` using the assigned
   company and website. For a candidate-only recovery, do not regenerate
   existing candidates: fetch the three exact files from the assigned results
   path, rehash them, rerun QA against those bytes, and create the missing
   evidence/screenshots locally. If the skill is not installed in this
   ChatGPT account, read and follow
   `skills/website-poc-generator/SKILL.md` from the public
   `git-content:chatgpt-worker` branch. Publish only if all three candidates
   pass native QA.
5. Upload the three candidate HTML files first to the assigned private
   `results/<result_slug>/run-<job-id>-epoch-<claim-epoch>/` path only when
   they are not already present. For candidate-only recovery, preserve the
   existing files unchanged. Then upload full QA evidence plus a manifest
   expiring exactly seven days after its recorded creation time to the
   existing `git-content-private:temp` branch under
   `evidence/<job-id>/epoch-<claim-epoch>/`. Use Git Data API blobs with
   `encoding: base64` for every artifact file, including HTML and text evidence;
   compute byte counts and SHA-256 values from the raw bytes before encoding.
   In the manifest, use repository-root-relative paths beginning with
   `evidence/<job-id>/epoch-<claim-epoch>/`; do not use paths relative only to
   the evidence directory, and do not list `manifest.json` inside its own file
   list.
   Do not use UTF-8 text writes for these files. Commit to the existing branch
   with `force: false`; on conflict reread its head and rebuild the commit.
   If the candidate commit succeeds but evidence upload fails, keep the
   candidates, do not signal, and report the recoverable partial state. Do not
   withhold candidate publication solely because evidence transfer later fails.
6. After both private commits report success, update only `signal.json` on the existing
   public `worker-evidence-ready` branch with a new random nonce, also using a
   base64 Git Data blob. Include no business, job, or worker details and no
   candidate/evidence files in that public signal commit. Do not signal if any
   artifact payload exceeds the supported request size or an upload fails.
7. Stop after the upload and signal operations succeed. Do not inspect Actions,
   mark the job completed, change the assignment,
   perform slot handoff, promote, or deploy. Public Actions verify the uploaded
   bytes and complete the job. Successful verification triggers the dispatcher
   to make the next eligible customer available in `current-todo`. The existing
   content-post workflow handles slot handoff.

If there is an assignment but any required upload operation is unavailable,
report the exact failed operation and do not claim success. Never process more
than one customer in a run. Keep customer data out of public commits and logs.
