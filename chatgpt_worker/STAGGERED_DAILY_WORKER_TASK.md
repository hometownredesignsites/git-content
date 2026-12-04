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

Protocol selector: if the live assignment contains
`lock_protocol: "in-progress-file-v1"`, use the single global lock procedure
in `skills/website-poc-generator/references/worker-lock-protocol.md` and skip
the epoch/heartbeat steps below. If it has no marker and contains
`claim_epoch`, keep using the legacy heartbeat procedure below. The dispatcher
must publish the marker before any worker switches protocols.

For legacy assignments, the first account to start wins by writing a fresh
heartbeat; other accounts must stand down while that heartbeat is fresh. The
assignment has a 36-hour pickup lease. A matching heartbeat starts a 60-minute
active inactivity window; the public dispatcher expires and reclaims the job
after 60 minutes without a newer matching pulse.

## Task instructions

On every daily run:

1. Read `private_automation/queue/generation/current-todo/assignment.json` from
   `git-content-private:chatgpt-worker`. If the file is absent, or its status
   is not `assigned`, do nothing and report `no assignment`.
2. Process only the assigned job. Use its exact job ID, claim epoch, worker ID,
   source row, result slug, and lease expiry. Never claim or select another
   customer. If the lease has expired or the assignment identity changes, stop
   without publishing.
3. Read the heartbeat mailbox. For an ordinary scheduled invocation, a matching
   pulse less than 60 minutes old with another invocation ID means another
   execution may be active; do nothing. If the pulse is 60 minutes old or more,
   do not overwrite it or try to reclaim the current epoch. The hourly public
   dispatcher expires the claim, preserves attempt history, clears the stale
   heartbeat, and publishes a new assignment with a higher epoch. Reread the
   assignment after that dispatch and process only the current epoch. A missing
   heartbeat during the 36-hour pickup lease may be acquired by the first
   worker; if an active lease had already begun, wait for the dispatcher when
   its mailbox is missing. Invocation history does not block a job after its
   60-minute active window expires. Inspect remote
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
   mailbox pulse is the renewal request; the public GitHub heartbeat Action
   applies it to the job and renews the lease. Do not update the job record or
   assignment directly. If the assignment changed, a newer epoch was issued,
   another worker may still be active, or the pulse is rejected/superseded,
   stop without publishing. If creating or updating the pulse conflicts,
   reread the assignment and mailbox; stop if a competing fresh pulse exists.
4. Before invoking the skill, if this persistent worker task chat lacks a
   passing preflight for the current GitHub integration, run the synthetic
   binary upload-identity check in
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
   `evidence/<job-id>/epoch-<claim-epoch>/`. Use the connected GitHub
   integration's Git Data API: read each local file as raw bytes, base64-encode
   those bytes in the runtime, and pass the encoded value directly to
   `create_blob` with `encoding: base64`. Compute byte counts, SHA-256 values,
   and Git blob IDs from the raw local bytes; confirm the returned blob IDs,
   committed tree, and non-forced ref update. Do not display payloads in
   user-facing chat or use UTF-8 text writes. If a call fails, inspect the
   error, correct the request, retry up to three times when recoverable, and
   try another file-write operation exposed by the same GitHub integration if
   available. Do not repeat an unchanged call or substitute text transport. If
   publication is still blocked, preserve the exact files and checkpoint, keep
   the nonce withheld, and continue safe local recovery.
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
   public `worker-evidence-ready` branch with a new random nonce through the
   connected GitHub integration. Include no business, job, or worker details
   and no candidate/evidence files in that public signal commit. Do not signal
   if any artifact upload fails or its blob/tree/ref identity is uncertain.
7. Stop after the upload and signal operations succeed. Do not inspect Actions,
   mark the job completed, change the assignment,
   perform slot handoff, promote, or deploy. Public Actions verify the uploaded
   bytes and complete the job. Successful verification triggers the dispatcher
   to make the next eligible customer available in `current-todo`. The existing
   content-post workflow handles slot handoff.

If there is an assignment but any required upload operation is unavailable,
report the exact failed operation and do not claim success. Never process more
than one customer in a run. Keep customer data out of public commits and logs.
