# Worker GitHub handoff

The hourly public dispatcher owns the queue. A queue-worker invocation reads
`private_automation/queue/generation/current-todo/assignment.json` from the
private `chatgpt-worker` branch and processes only the `job` included in that
assignment. Do not poll the whole queue, claim another job, or modify the
assignment or job record directly.

## Lease renewal

Each worker account checks the shared inbox once daily at its staggered time.
The assignment has a 36-hour pickup lease to wait for an available worker. The
first accepted heartbeat changes it to a renewable 60-minute active lease. At
startup and at least every 15 minutes while working, write
`private_automation/queue/generation/current-todo/heartbeat.json` with:

- `schema_version: 1`
- the exact `job_id`, `claim_epoch`, and `worker_id` from the assignment
- a fresh `heartbeat_at_utc` timestamp in UTC

A public Action validates the heartbeat and renews the lease using a fenced
update. If the assignment changes, the lease expires, or the heartbeat write is
rejected, stop work and do not publish. If a heartbeat file for the same
assignment already has a fresh timestamp, another invocation is active; do not
start a duplicate run.

## Publish and signal

Use the assigned `result_slug`, job ID, and epoch for the immutable candidate
path on private `chatgpt-worker`:

`results/<result_slug>/run-<job-id>-epoch-<claim-epoch>/`

Publish the complete evidence tree on the existing private `temp` branch at:

`evidence/<job-id>/epoch-<claim-epoch>/`

Include a manifest with exact seven-day expiry, file paths, byte counts, and
SHA-256 values. Keep all evidence private; never create per-run branches or put
candidate/evidence content in a public repository or artifact.

After both uploads succeed, update only `signal.json` on the existing public
`worker-evidence-ready` branch with a fresh random nonce. Include no job,
worker, or business data. The signal triggers GitHub Actions to verify the
current claim, manifest, evidence bytes, and all three candidate bytes. Actions
then complete the job and advance `current-todo`; the worker does not read back
remote files, inspect Action runs, change queue completion state, or perform
content-post slot handoff.

If upload or signal write fails, report the specific failed operation. Do not
report completion. Do not stop merely because downstream Action results are not
yet visible to the worker.
