# Staggered ChatGPT worker task

Each worker account runs this daily at its staggered time. The public GitHub
dispatcher publishes the next eligible customer into the private
`current-todo/assignment.json` inbox hourly and immediately after successful
verification. Workers never poll the full queue or choose a customer.

## Every run

1. Before doing any other work, fetch the current branch-head copies of this
   task file (`chatgpt_worker/STAGGERED_DAILY_WORKER_TASK.md`), the
   `website-poc-generator` skill
   (`skills/website-poc-generator/SKILL.md`), and the generation worker
   contract (`chatgpt_worker/GENERATION_WORKER_CONTRACT.md`) from
   `hometownredesignsites/git-content:chatgpt-worker`. Follow those fetched
   copies, not cached skill text or older saved task instructions. Record the
   branch and commit SHA when exposed; if files were fetched but the commit
   SHA is unavailable, record that limitation plus each fetched blob SHA and
   continue. Then read the live private
   queue README and schemas from
   `hometownredesignsites/git-content-private:chatgpt-worker`. Do this before
   reading the assignment or lock. If the current public instructions cannot
   be fetched after trying the available GitHub read routes, make no production
   changes and report the exact failed read.
2. Read `private_automation/queue/generation/current-todo/assignment.json`.
   If it is missing or not `assigned`, report `no assignment` and stop.
   Before step 3, perform the skill's fresh current-invocation output-storage
   and Python preflight. A prior invocation's rate-limit or blocked report is
   not this invocation's result. If a momentary rate limit prevents the cell
   from running, continue read-only assignment checks and source research
   during its retry interval, then run a fresh minimal output-canary cell, up
   to three total attempts as described in the runtime matrix. Do not generate
   candidates or acquire/replace a lock until the canary passes. If the service
   explicitly reports an account usage cap or reset window, do not retry during
   that window, acquire/replace a lock, or write production state. Leave the
   assignment and any existing lock unchanged. Do not ask another worker to
   repair this attempt.
3. Read `current-todo/in-progress.json`. If an unexpired lock exists for the
   same job and its worker email matches this account (or, when email is
   unavailable, its display name matches), resume with that exact `lock_id`.
   Do not rewrite the lock or start overlapping work in this account. If an
   unexpired lock belongs to another account, stand down. If no lock exists,
   create one with a fresh UUID `lock_id`, invocation ID, customer name, worker
   display name/email (use `null` when unavailable), start time, and 90-minute
   expiry. Set `worker_id` to that invocation UUID; it is not a stable runtime,
   account, or GitHub user ID. Generate a separate UUID for `lock_id`. Missing
   account identifiers do not block lock acquisition. If an expired lock
   exists for this same assigned job, replace it with fresh invocation and
   lock UUIDs and a new start time; never reuse either expired value. Commit the
   new lock to the existing private branch with a non-forced update. This
   compare-and-swap is the reclaim point: if the update conflicts, reread the
   assignment and lock. If another unexpired lock won, resume only if it is
   this account's exact invocation; otherwise stand down. If the original
   expired lock remains on the same assigned job, rebuild from the latest
   branch head using a fresh lock ID and retry. Never replay a stale commit. If
   the expired lock names a different job from the live assignment, stop and
   report inconsistent queue state.
4. Process only the assigned job. Do not claim another job or edit queue/job
   completion state.
5. Follow the skill to create Forty, Landed, and Story, run static and
   available Chromium QA using only the worker-installed native Chromium
   executable via its explicit path (never Playwright's managed browser), and
   record exact HTML bytes/digests. Upload all three HTML
   files first to the private results path:
   `results/<result_slug>/run-<job-id>-lock-<lock-id>/`.
   This upload is mandatory immediately after the minimum pre-upload gate,
   before full browser QA. Before that upload, require pairwise-distinct
   SHA-256 values; the correct Forty image-tile, Landed alternating-spotlight,
   and Story divided-editorial/gallery structural signatures; each slot's
   exact nine-token palette; required HTML5 UP / CC BY 3.0 attribution and
   modification comments in both HTML and CSS; and no unsupported claims,
   invented contact details, external runtime dependencies, file-upload
   controls, or active form submission. If any check fails, correct the saved
   candidates and repeat the complete gate. Never publish identical or
   wrong-template candidates as a provisional checkpoint. Create one GitHub
   blob per file with its complete runtime-generated base64; the action's
   inline `content` string is the runtime-to-GitHub transfer channel, so no
   local-path or file-reference argument is needed. Passing the exact Python
   result unchanged as the next GitHub tool's `content` argument is the
   intended transfer and is allowed; no additional file bridge is required. Keep it
   out of normal user-facing messages. Do not defer or skip a call based on an
   anticipated transfer issue or missing path argument. If the action schema
   lacks `content` or an actual call reports a payload-size/transfer error,
   record the exact evidence and use a supported transfer bridge or
   authenticated Git Data API client over raw bytes. Compute each expected Git
   blob SHA from the exact saved raw bytes before calling GitHub. Add the
   returned blob SHA to the tree only when it matches; record expected and
   returned values immediately. A mismatch means the uploaded bytes differ:
   regenerate base64 from the saved raw file and retry once. If the call
   errors, returns no SHA, or still mismatches, preserve the exact responses,
   mark only that file blocked, continue all other safe work, and do not
   publish an incomplete candidate tree. A preview that looks truncated is
   not itself a mismatch. The provisional upload preserves the generated
   bytes at that point; it does not freeze a candidate with a QA-proven defect.
   Native QA is a repair loop, not a reason to abandon a candidate. If an
   executed check identifies a safe deterministic HTML/CSS defect, make the
   narrow repair without requesting permission, preserve the content/design
   outside that fix, record before/after digests, replace the affected file in
   the current lock's results path, and rerun all required checks for its final
   bytes. For malformed `:root` declarations where literal backslash-plus-`n`
   separators prevent the palette from resolving, replace only those
   separators with actual newlines and verify all nine palette properties in
   computed style. Update evidence and manifest to the final candidate bytes.
6. Publish the composite `native-qa.json` and seven-day `manifest.json` to
   the existing private `temp` branch at `evidence/<job-id>/lock-<lock-id>/`.
   The QA JSON retains the exact verifier-required top-level fields and
   includes `source_summary`, `repair_history`, and `run_state_snapshot`
   sections. Keep mutable `run-state.json` and readable `index.md` local-only;
   do not upload separate `repairs.json`, `run-state.json`, or `index.md`
   files. The manifest lists only `native-qa.json` and is uploaded separately.
   Do not make a ZIP, transfer bundle, or separate file-preparation tool a
   prerequisite; use the per-file raw-byte upload procedure in the skill. A generic analysis-service
   error is not an upload result: perform the bounded same-invocation recovery
   and do not stop with “try again later” or wait for a new user request.
   Respect explicit quota/reset limits and never switch workers or executors to
   bypass them. Use the GitHub integration's base64 blob operation and the
   returned blob IDs; compare each returned blob SHA with the locally computed
   Git blob SHA; do not read blobs back. Record both values and the result in the
   run checkpoint. A mismatch means the bytes differ: rebuild base64 from the
   saved raw file and retry once. If mismatch persists, mark only that file
   blocked, preserve both responses, and continue every other safe operation.
   A truncated preview alone does not establish a mismatch. Make every
   required upload call even if a different file's corrected retry fails. An
   explicit error or missing SHA also gets one corrected retry. Create the
   required evidence tree and commit only when every required file's returned
   SHA matches its expected SHA. Do not
   change manifest values to make an unexpected blob pass; the manifest must
   describe the authoritative saved files. Do not send the nonce unless both
   complete private ref updates succeed. Screenshot
   uploads are optional best-effort: make at most one
   direct upload attempt per screenshot, store successful copies under
   `optional-screenshots/` without listing them in the manifest, and continue
   if any screenshot cannot be uploaded. Screenshots must not delay or block
   the required evidence commit or nonce. If a required upload call fails,
   correct and retry it once; if a real error persists, mark only that stage
   `BLOCKED`, preserve the exact response and completed writes, and continue
   other safe work. Local-only candidate/evidence files may be delivered as
   `PARTIAL`; they do not constitute a completed or verifier-ready run. Do not
   create branches.
7. After the candidate checkpoint and required evidence commit succeed,
   update only
   `git-content:worker-evidence-ready/signal.json` with a fresh random nonce.
   Stop after that push. The public Actions verifier checks the package,
   completes the job, removes the matching lock and assignment, and triggers
   the next dispatch. The batch dispatcher stages the three verified candidates
   together on `content-post/main` and maintains the shared `todo-current` inbox.

If any operational step remains blocked after its specified corrected retry,
block only that step and continue every remaining safe, independent task. In
particular, a failed candidate upload does not excuse skipping full QA or
local evidence preparation: test the frozen local HTML, save the complete
evidence package, and provide links to all saved files. If QA passes and the
assignment/lock still authorizes writes, attempt the independent evidence
commit even if candidate publication is pending; record both publication
states separately and withhold the nonce until both refs succeed. If evidence
upload fails, continue candidate publication and preserve evidence locally.
If QA cannot pass, finish other candidate/QA units and deliver the HTML with
accurate partial results; never label incomplete QA `PASS` or signal it as
ready. If the lock changes or expires, stop production writes but finish local
checks and package any already-created files when possible. Never stop at a
generic `BLOCKED` message while safe work remains. Do not bypass the fresh
output canary, current assignment/lock, or explicit account-quota restrictions.
The final report must link every saved deliverable and include the exact
operation and response for each incomplete stage.

## Resume and interruption

Save the live job ID, lock ID, output path, candidate hashes, and completed
phases in `evidence/run-state.json`. A retry by the same account may continue
its live lock using the same `lock_id`. Any worker may reclaim the same
assigned job after expiry by atomically replacing the lock with a fresh UUID;
the dispatcher does not need to clear it or republish the assignment. The old
lock ID is fenced immediately. Stop publishing as soon as the current lock is
no longer live; the 90-minute expiry is a hard processing limit.

If a transient tool interruption occurs, preserve finished work and continue
from the checkpoint. Publish the HTML candidates before the larger evidence
package. Never send the public nonce until both private publication commits
succeed and native QA is `PASS`. Do not read Action runs, complete the job,
clear the lock, promote, deploy, or run content-post handoff from the worker.
