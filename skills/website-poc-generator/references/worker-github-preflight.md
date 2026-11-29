# Queue worker GitHub preflight

Use this checklist for scheduled queue-worker runs before claiming any production job. The GitHub repository browser may return a directory listing when given a directory path; request the exact file path below. A listing for a directory does not mean the contract is absent.

## Repositories, branches, and files

Keep the branch roles explicit. The public skill remains on `hometownredesignsites/git-content:chatgpt`; the public worker contract and workflow are on `hometownredesignsites/git-content:chatgpt-worker`, which is the public repository's default branch.

Read these individual files:

1. Skill instructions: `hometownredesignsites/git-content`, branch `chatgpt`, file `skills/website-poc-generator/SKILL.md`.
2. Worker contract: `hometownredesignsites/git-content`, branch `chatgpt-worker`, file `chatgpt_worker/GENERATION_WORKER_CONTRACT.md`.
3. Worker operations: `hometownredesignsites/git-content`, branch `chatgpt-worker`, file `chatgpt_worker/README.md`.
4. Private queue contract: `hometownredesignsites/git-content-private`, branch `chatgpt-worker`, file `private_automation/queue/generation/README.md`.
5. Private job schema: `hometownredesignsites/git-content-private`, branch `chatgpt-worker`, file `private_automation/queue/generation/schemas/job.schema.json`.
6. For a specific job, read `private_automation/queue/generation/jobs/<job-id>.json` from that same private branch. Use the job ID provided by the scheduler or obtained from the private queue; do not substitute an example job.
7. Evidence verification workflow: `hometownredesignsites/git-content`, branch `chatgpt-worker`, file `.github/workflows/purge-private-worker-evidence.yml`. Confirm that it declares the `worker-evidence-ready` repository-dispatch event before attempting dispatch. Do not search for this workflow in the private repository.

If a tool returns a folder response for one of these paths, request the listed leaf file directly. If that exact file is denied or unavailable, report its repository, branch, path, and the tool response. Do not conclude that a contract or capability is missing based only on a directory response or a broad repository search.

## Capability gate

Before claiming, confirm that the connected GitHub integration can perform the required operations in this run:

- Read the private generation job and current claim state from `git-content-private:chatgpt-worker`.
- Update that job with claim fencing and conflict detection; retain the exact job ID, `claim_epoch`, `worker_id`, and lease in the current run context.
- Write candidate HTML to the assigned results path on `git-content-private:chatgpt-worker`, and evidence plus its seven-day manifest to the matching path on `git-content-private:temp`.
- Read back every candidate and evidence file and verify exact bytes and SHA-256 values.
- Dispatch `worker-evidence-ready` to public `git-content` with the exact job ID, claim epoch, and worker ID, then inspect the resulting Action conclusion and require success.
- Stage and verify all three immutable snapshots on `content-post` branches `chatgpt-slot1`, `chatgpt-slot2`, and `chatgpt-slot3`; update the private job's handoff state only after all three are verified.

This is a read-only preflight: do not create probe commits or test files on production job, evidence, or slot branches. Verify operation availability from the connected integration's documented tools and access to the exact repositories and branches. A secret name or workflow file alone does not prove the scheduled worker can use the capability. If an operation cannot be confirmed before the claim, mark that operation unverified and stop without claiming; report the specific blocker. Do not disable or re-enable the scheduled automation yourself.

## Failure report

When preflight is blocked, state:

- That no production job was claimed and no customer files or repository state were changed.
- The exact repository, branch, file path, or operation that failed.
- Whether the failure was a directory response, access denial, missing branch/file, or unavailable GitHub operation.
- Which required capability remains unverified.

Do not report a contract as missing when its exact leaf file was not successfully requested. Do not claim the worker is ready merely because repository files or Actions secrets exist.
