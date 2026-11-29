# Queue worker GitHub preflight

Run this before claiming a production generation job. The skill is read from public `git-content:chatgpt`; worker contracts and workflows are on public default branch `git-content:chatgpt-worker`.

## Read the exact contract files

Request each file directly. A directory listing is not proof that a file is absent.

1. `git-content:chatgpt` — `skills/website-poc-generator/SKILL.md`.
2. `git-content:chatgpt-worker` — `chatgpt_worker/GENERATION_WORKER_CONTRACT.md`.
3. `git-content:chatgpt-worker` — `chatgpt_worker/README.md`.
4. `git-content-private:chatgpt-worker` — `private_automation/queue/generation/README.md`.
5. `git-content-private:chatgpt-worker` — `private_automation/queue/generation/schemas/job.schema.json`.
6. If the scheduler supplies a job ID, `git-content-private:chatgpt-worker` — `private_automation/queue/generation/jobs/<job-id>.json`.
7. `git-content:chatgpt-worker` — `.github/workflows/purge-private-worker-evidence.yml`.

If a leaf path is denied or unavailable, report the repository, branch, path, and exact tool response. Do not claim the worker contract is missing based on a folder response or broad search.

## GitHub operations and safe writes

The connected integration may expose GitHub database operations such as `fetch_file`, `create_blob`, `create_tree`, `create_commit`, and `update_ref` instead of a local Git shell. Use the operations actually documented by that integration. The checked-in publisher scripts that invoke local `git` subprocesses are reference implementations; do not assume they run in ChatGPT or have credentials.

For a branch update, read the current ref and tree, record the branch head SHA, and fetch the exact files needed for the transition. Decode `fetch_file` Base64 content before parsing or hashing it. Build blobs from the exact bytes, create a tree based on the observed tree, and create a commit whose parent is the observed head. Advance the ref only with a non-force fast-forward update. If the integration requires an expected-head precondition, confirm its documented behavior rejects a changed head atomically; never use force merely to make a stale update succeed. If the tool cannot provide a non-force fast-forward or an equivalent atomic compare-and-swap, mark the write capability BLOCKED.

After each successful update, fetch every changed file again. Compare decoded bytes and SHA-256 values to the submitted bytes. On a ref conflict, reread the branch and job, then repeat only if the same job ID, worker ID, claim epoch, and unexpired lease are still current. Never update a stale claim or overwrite a conflicting immutable slot snapshot.

## Controlled integration capability test

Before the first production claim, validate write semantics with synthetic data on uniquely named temporary branches. Do not use the production queue branch, evidence `temp` branch, or the three production slot branches for probes.

- On an isolated private test branch, publish one synthetic candidate and one synthetic evidence package using blobs, trees, commits, and a ref update. Read them back, compare exact bytes and SHA-256, and confirm the observed head advanced from the recorded parent.
- On an isolated synthetic job branch, perform a claim-fenced update for a fake job. Construct a second update from the stale parent and confirm the ref update is rejected and the head remains unchanged. Then reread the current claim and demonstrate that a valid update based on the latest head succeeds. Use fake IDs and timestamps only.
- On three isolated `content-post` test branches, stage synthetic Forty, Landed, and Story files with the established queue and draft paths and metadata shape. Read back all three branches and verify exact bytes and digests. Update the synthetic job to handed-off only after all three readbacks pass.
- On `git-content:worker-evidence-ready`, update only `signal.json` with a fresh random nonce, create a commit based on the observed head, and advance the ref without force. Confirm it starts the public evidence verifier and that the run and jobs can be inspected. The commit must contain only the nonce marker and no job identifiers, business data, candidate files, or evidence.
- Delete the temporary test branches after recording results. If the integration cannot remove them, report their exact names for cleanup and do not run further tests that create branches.

Record each operation, observed old/new ref SHA, readback digest, stale-update result, and cleanup result. Do not include real business content in the test. A tool listing, repository-level `push: true`, source code, or secret name is not proof that these behaviors work.

## Evidence verifier

The private repository must expose the isolated `temp` branch. The public workflow listens for pushes to `git-content:worker-evidence-ready`; each push scans `temp` and creates one matrix job per manifest matching a current unexpired claim. Confirm the exact workflow exists on `git-content:chatgpt-worker` and is also present at `.github/workflows/purge-private-worker-evidence.yml` on `git-content:worker-evidence-ready`. GitHub evaluates the workflow from the pushed branch. Keep its discover and verify jobs synchronized with the default-branch workflow; the signal-branch copy does not need the scheduled purge job. Do not call `repository_dispatch`; the connected integration does not need that operation.

After publishing and reading back evidence, update only `signal.json` on `git-content:worker-evidence-ready` with a fresh random nonce and no job ID, worker ID, or business data. Create a commit based on the observed branch head and advance the ref without force. Record its commit SHA. Inspect public `git-content` workflow runs for a run whose `head_sha` equals that signal commit, then inspect its jobs. Require a passing job named exactly `verify-<job-id>-epoch-<claim-epoch>` and confirm it checked the SHA-256 of the manifest just read back. If the signal update conflicts, the Action does not start, no matching job appears, or it fails, do not complete the job.

## Slot staging and claim fencing

Confirm access to `content-post` branches `chatgpt-slot1`, `chatgpt-slot2`, and `chatgpt-slot3`. Use the integration operations and controlled test above to establish non-force, conflict-checked updates and exact-byte readback on all three. Preserve the established site slug, queue batch snapshot, draft, and metadata paths. Stage every slot before changing the real job's handoff status. If any slot conflicts or fails readback, leave the job pending and report the partial state; never mark it handed off.

For production queue updates, reread the specific job and validate job ID, worker ID, claim epoch, active status, and lease before committing. Build updates on the latest observed branch head and use non-force fast-forward or verified atomic compare-and-swap. On conflict, read and validate the same claim before retrying. After generation completion the claim is cleared; handoff updates must instead confirm the completed result and reserved batch ID, and only mark `handed_off` after all three slot readbacks pass.

## Readiness gate and failure report

Before claiming, confirm:
- The exact public and private contract files are readable.
- The private `chatgpt-worker` and `temp` branches are accessible.
- Controlled private candidate/evidence writes and byte-for-byte readback pass.
- The public signal branch can be advanced with a nonce-only marker and the resulting verifier run can be inspected.
- The evidence verifier workflow exists on both `chatgpt-worker` and `worker-evidence-ready`, and its discover and verify jobs match.
- Controlled staging/readback passes on all three isolated content-post test branches.
- A stale claim/ref update is rejected and a valid current-head update succeeds.
- Temporary test branches were removed.

If any item is BLOCKED or UNVERIFIED, report its exact repository, branch, file path or operation, evidence observed, and what is required to clear it. Do not claim a production job, change schedule state, or report READY until every item passes. A new job must also be individually checked for claimability before it is claimed.
