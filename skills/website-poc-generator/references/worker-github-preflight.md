# Worker GitHub handoff

The hourly public dispatcher owns the queue. A queue-worker invocation reads
`private_automation/queue/generation/current-todo/assignment.json` from the
private `chatgpt-worker` branch and processes only the `job` included in that
assignment. Do not poll the whole queue, claim another job, or modify the
assignment or job record directly.

## Select the ownership protocol

If the live assignment contains
`lock_protocol: "in-progress-file-v1"`, follow
[`worker-lock-protocol.md`](worker-lock-protocol.md). That mode has one global
in-progress file, a fixed expiry, and no epochs or heartbeat writes. Skip the
legacy lease-renewal instructions and the per-chat synthetic upload probe;
publish actual files with exact-byte Git blob verification.

If the assignment has no lock-protocol marker and contains `claim_epoch`, it is
still on the legacy protocol below. Continue its heartbeat and epoch rules;
the skill update alone does not migrate the dispatcher or private schemas.
Never combine the protocols.

## Legacy lease renewal

Each worker account checks the shared inbox once daily at its staggered time.
The assignment has a 36-hour pickup lease to wait for an available worker. A
matching mailbox heartbeat starts a 60-minute active inactivity window. At
startup and at least every 15 minutes while working, write
`private_automation/queue/generation/current-todo/heartbeat.json` with:

- `schema_version: 1`
- the exact `job_id`, `claim_epoch`, and `worker_id` from the assignment
- the execution's `invocation_id`
- a fresh `heartbeat_at_utc` timestamp in UTC

Generate the ID once for a genuinely new invocation, save it with the claim
identity in `evidence/run-state.json` before the first heartbeat, and include it
in progress/handoff reports. Reuse it for retries and continuations of that same
invocation. If the current heartbeat has the same claim identity and saved ID,
it is this invocation's own lock: renew it and continue. A different fresh ID
means a separate execution may be active; do not overwrite it.

A public Action validates the heartbeat and renews the stored lease using a
fenced update. The hourly dispatcher expires claims after 60 minutes without a
newer matching mailbox pulse, regardless of invocation ID or the longer pickup
expiry shown in the assignment. It preserves attempt history, clears the stale
heartbeat, and publishes the same job at a higher claim epoch. Workers must
wait for this dispatcher recovery rather than clearing or replacing stale
heartbeats themselves. If the mailbox is absent during the original pickup
lease, the first worker may acquire it; if it is absent after an active lease
began, wait for dispatcher recovery.

## Legacy publication capability preflight

This synthetic probe is only a legacy-protocol requirement. The simplified
lock protocol does not repeat synthetic publication tests for each new chat or
account; it verifies the actual candidate and evidence blobs during upload.

For production work, check the upload route early. Use the connected GitHub
integration as the publisher.
For Git Data API writes, read a file created in the local runtime as raw bytes,
base64-encode it in the runtime, and pass that value directly in the GitHub
integration's `create_blob` tool call with `encoding: base64`. Do not display
the payload in user-facing chat. The check must use the same worker account and
integration operation intended for publication, and prove that the returned
Git blob SHA, committed tree entry, and updated existing ref all match the
locally computed Git blob ID with `force: false`. Merely seeing GitHub write
tools or successfully uploading text is not proof of this binary route.

**Base64 in the GitHub tool argument is the approved exact-byte transport.**
It is not the prohibited lossy UTF-8/text-file fallback. Do not reject a
`create_blob` call merely because its `content` parameter is represented as a
string: with `encoding: base64`, that string is the Git Data API's byte-safe
request representation. The prohibition is against changing file bytes into
UTF-8 text, sending payloads in conversational narration, or using a tool
operation that normalizes the artifact. Keep the encoded value inside the
GitHub tool argument only.

If this persistent worker task chat has no passing result for the current
integration, run a synthetic binary upload-identity probe on the existing
private `temp` branch before production publication, ideally before generation.
A fresh chat without the
result, a new account, or a GitHub integration/tool change requires a new
probe. Create the synthetic payload as a local file, base64-encode its exact
bytes in the runtime, and pass that value directly in the GitHub integration
tool call. This tests the same file-to-blob path used for production; no
separate upload service or attachment operation is required. Do not display
the base64 in user-facing chat. Use a fresh synthetic UUID and epoch 1 under
`evidence/<synthetic-uuid>/epoch-1/`, include a valid seven-day manifest, and
use a deterministic 64 KiB payload containing NUL and non-UTF-8 values. Build
the blob from the exact local file bytes. Compute the expected Git blob ID as
SHA-1 of
`b"blob " + decimal_byte_length + b"\0" + raw_bytes`. Require the GitHub
`create_blob` response SHA to match. Commit that blob and a valid seven-day
manifest to the existing `temp` ref using `force: false`; verify the updated
ref and tree entry point to the same blob SHA and byte size. This proves the
exact payload is present even if a helper's raw-byte fetch incorrectly decodes
it as UTF-8. If the API returns JSON with base64 `content`, decoding and
comparing those bytes is an additional check. A `UnicodeDecodeError` from a
raw-byte fetch is a readback limitation, not a failed base64 write, when the
returned blob SHA, tree entry, and ref update all match. This is a transport
smoke test, not a production verifier run. Do not touch production results or
queue records, create branches, or update the public signal. Remove the probe
from the current `temp` tree with another non-force commit after identity
verification when the interface supports deletion; if not, leave its valid
seven-day manifest for the existing weekly purge. If the probe fails, inspect
the tool error and request schema, correct the call, retry up to three times
for a recoverable error, and try other GitHub write operations exposed by the
same integration if available. Do not repeat an unchanged call. A failed probe
gates publication but does not invalidate a live assignment or require
abandoning local work: continue source research, generation, and QA, save the
exact outputs and checkpoint, and return to publication recovery.

Keep the successful result in this persistent worker task chat. The probe
establishes support only for the tested GitHub integration route and payload
size. Before production writes, compare each file's encoded request size with
the tested or documented tool limit. If a call fails, inspect the error and
tool schema, correct the request, retry up to three times for a recoverable
error, and try other file-write operations exposed by the same GitHub
integration if available. Do not repeat an unchanged call, switch to
conversational text transport, or abandon local work. If all supported write
calls fail, preserve the exact package and checkpoint, keep the nonce withheld,
and report the specific unresolved operation. Never use UTF-8 text transport
as a fallback.

## Publish and signal

Use the assigned `result_slug`, job ID, and epoch for the candidate checkpoint
path on private `chatgpt-worker`:

`results/<result_slug>/run-<job-id>-epoch-<claim-epoch>/`

Publish the complete evidence tree on the existing private `temp` branch at:

`evidence/<job-id>/epoch-<claim-epoch>/`

Keep candidate HTML and evidence private; never create per-run branches or put
candidate/evidence content in a public repository or artifact.

After the minimum pre-upload gate in the skill, publish all three HTML files
together as a provisional candidate checkpoint. This commit only preserves the
files; it does not assert full QA, trigger verification, or authorize handoff.
Complete the full static and Chromium QA against the uploaded exact bytes.
While no evidence manifest or signal exists, a QA correction may update this
provisional candidate set; reupload the changed bytes and rerun every affected
check. Once full QA passes, freeze the candidate set.

Then publish the complete evidence tree and manifest as one commit on `temp`.
The manifest must expire exactly seven days after creation and include each
evidence file's repository-root-relative path, byte count, and SHA-256 value.
Only after both candidate and evidence ref updates are confirmed and full native
QA is `PASS`, update `signal.json` on the existing public
`worker-evidence-ready` branch with a fresh random nonce. Include no job,
worker, or business data. The signal triggers GitHub Actions to verify the
current claim, manifest, evidence bytes, and all three candidate bytes. Actions
then complete the job and advance `current-todo`; the worker does not inspect
Action runs, change queue completion state, or perform content-post slot
handoff.

If full QA or evidence publication is interrupted after the candidate
checkpoint, preserve the candidates and resume by fetching and rehashing them.
If QA corrections are required before evidence or signal publication, update
the provisional checkpoint and repeat affected QA. If both private commits
succeed and the signal update fails, preserve both commits and report that the
signal is the only remaining step. Do not roll back valid files or create
another branch to recover. Once full QA has passed, do not alter the frozen
candidate set unless you rebuild and verify matching evidence before signaling.
Never send a second signal when the first signal's outcome is uncertain.

For an ordinary successful commit, the GitHub verifier owns remote SHA-256
content verification. Compare each returned Git blob SHA with the Git blob ID
computed locally from that file's exact bytes, and confirm the committed tree
contains those blob IDs. Use raw-byte or base64 readback during recovery when
the integration supports it; do not treat a UTF-8 decoding error as evidence
that the stored blob differs. Never send the signal when either private commit
is absent, its blob IDs do not match, or its status is uncertain.

If an upload or signal write fails, inspect the error, correct and retry the
operation up to three times when recoverable, and reconcile uncertain outcomes
by rereading the affected branch and tree before another write. For a
non-fast-forward rejection, rebuild against the latest observed head. Preserve
confirmed commits and resume only the missing stage. Report completion only
after both private commits and the nonce write are confirmed. Do not stop
merely because downstream Action results are not yet visible to the worker.
