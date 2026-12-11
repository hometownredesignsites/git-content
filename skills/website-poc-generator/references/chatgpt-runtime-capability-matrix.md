# ChatGPT-native runtime and QA

This skill runs entirely in the active ChatGPT session. Its required QA is limited to checks that session can perform against the exact saved candidate bytes. Do not retrieve or reconstruct GitHub runner chunks, transfer repository scripts into Python Run, invoke the official 27-check suite, or depend on another person, app, or external service for a passing result.

## One-time session preflight

Before generation, check only the capabilities this run needs:

1. Can this session save the three HTML files and evidence to a downloadable output location? The first Python cell must be an isolated output preflight only; do not combine directory creation with imports or candidate-generation logic that could continue after a failure. Check the established downloadable root, create a fresh run-specific child directory and its `evidence/` subdirectory inside `try`, then create, read back, compare, and delete a canary file inside `evidence/`. Catch `OSError`/`PermissionError` from both `mkdir` and canary operations and print the blocked status to the chat; never try to write an error JSON into the denied directory. Do not reuse earlier run folders or try multiple sibling paths when the same root is denied. Use another path only if the runtime documents it as downloadable; never assume `/tmp` or the working directory is downloadable. Do not generate candidates or make production writes unless this check passes. A tool-service rate limit that prevents the cell from running is not an output-storage failure. While waiting for a momentary rate-limit retry, read-only source research and planning may proceed, but no candidate may be generated/saved and no production lock or repository state may be written. If the cell ran and found the filesystem unavailable, stop before source research and candidate generation.

Use this shape, substituting only the runtime's documented downloadable root:

```python
from pathlib import Path
from uuid import uuid4

download_root = Path(DOCUMENTED_DOWNLOAD_ROOT)
run_dir = download_root / f"website-poc-{uuid4().hex[:12]}"
evidence_dir = run_dir / "evidence"
try:
    if not download_root.is_dir():
        raise OSError(f"Download root is unavailable: {download_root}")
    evidence_dir.mkdir(parents=True, exist_ok=False)
    canary = evidence_dir / ".write-canary"
    canary.write_bytes(b"website-poc-output-preflight")
    if canary.read_bytes() != b"website-poc-output-preflight":
        raise OSError("Output canary read-back mismatch")
    canary.unlink()
except OSError as exc:
    output_storage_ok = False
    print({"output_storage": "BLOCKED", "path": str(evidence_dir),
           "error_type": type(exc).__name__, "error": str(exc)})
else:
    output_storage_ok = True
    print({"output_storage": "PASS", "path": str(run_dir)})
```

Do not execute the source-research or generation cells unless `output_storage_ok` is `True`.
2. Is Python Run available, and can it read the exact saved bytes and calculate SHA-256?
3. Is Playwright importable, and can it drive the worker's native Chromium executable? Playwright is the automation client; its managed browser download is not the browser for this worker. Locate only a browser installed in the worker environment, preferring an explicitly configured `CHROMIUM_PATH`, then `shutil.which()` for `chromium`, `chromium-browser`, `google-chrome`, `google-chrome-stable`, or `chrome`, then the platform's standard system-browser locations. Resolve the path, verify it exists and is executable, and reject paths inside a Playwright package or browser cache. Launch only that exact path with async Playwright, for example `await p.chromium.launch(headless=True, executable_path=native_chromium_path)`. Never call `p.chromium.launch()` without `executable_path`, and never fall back to Playwright's managed browser. Do not install or download a browser. Read `browser.version` and smoke-test with `page.set_content()`; do not use local HTTP navigation for this check. Record the resolved executable path and browser version. If no worker-installed executable is found or it fails to launch, record the discovery result and exact launch error, continue static QA, and deliver the candidate checkpoint and local partial package; do not report browser PASS, publish passing evidence, or send a nonce.
4. Can the selected Chromium accept the exact HTML using `page.set_content()`, set 1440×900 and 390×844 viewports for the full check set, measure contact layout at 768×900, and save screenshots?

Use the active notebook event loop correctly: `await main()` when it is already running; do not call `asyncio.run()` in a running loop. Prefer `async with async_playwright() as p:` so the Playwright manager is cleaned up by its context manager. Close the browser in a `finally` block, but do not additionally call `p.stop()` from that pattern. Read `browser.version` as the documented string property, without calling or awaiting it. Do not wait for network idle. Record the observed capabilities once in `evidence/native-qa.json`; do not repeat an executed capability preflight during the same run.

### Transient Python/analysis-service recovery

Distinguish a tool-service failure from a completed capability check. Messages such as `Analysis Errored`, an unavailable Python/data-analysis service, or a cell cancellation before it returns a result mean the check has **no result**; they do not prove Python or Chromium is unavailable and are not candidate failures. A previous invocation's error is never the current invocation's capability result: each fresh worker invocation must make its own one-cell runtime/output preflight after it sees an assigned job and before it acquires or replaces the global lock. Do not inherit a prior worker's `BLOCKED` label as a current check result.

A generic message such as “I can't do more advanced data analysis right now” is not by itself an account quota, an actual GitHub publication failure, or a reason to wait for a new user request. Apply the bounded recovery below during the same worker invocation. Do not abandon completed local work or report a publication blocker before attempting the prescribed fresh minimal probe, unless the runtime explicitly reports a quota/reset window or prevents any further tool call. If the probe remains unavailable, mark only the Python-dependent operation `INTERRUPTED` or `BLOCKED` as appropriate, record the exact service message and attempts, preserve the same run directory and lock state, and continue any safe independent work. Do not route around an explicit quota by switching workers or executors.

For a momentary tool rate limit (for example, an explicit `429` or brief “try again” response without an account-quota/reset notice), do not end the invocation immediately. Keep the failed cell unchanged and do not replay it. While waiting for its stated retry interval—or 30 seconds when no interval is given—continue only independent read-only preparation: reread the current assignment and lock, fetch current skill references, research the assigned business using available read-only sources, and prepare a source-fact/design plan in working context. Do not generate or save candidates, acquire/replace a lock, or write GitHub state while output preflight is unconfirmed. Then run a fresh minimal cell that performs only the output canary. If the first retry is still explicitly momentary-rate-limited, do one final retry after the stated interval (or a further 30 seconds); cap at three total preflight attempts. When it passes, immediately reread assignment and lock, acquire/resume only if still eligible, create the fresh run directory and checkpoint, and continue using the read-only preparation. If state changed, discard that preparation and follow the new live assignment. If a preflight cell actually runs and reports a filesystem permission/storage error, do not keep retrying paths; stop artifact-dependent work.

Run directories and notebook files are local to the runtime that created them; they are not automatically shared across chats, accounts, workers, or fresh Python environments. Resume a prior run only when the current invocation can access and verify its exact directory and checkpoint. Never report historical paths, hashes, or checkpoint statuses as evidence for a new runtime.

For an interrupted **production** run whose local directory is unavailable, do not stop solely because that path is missing. Reread the live assignment, job record, global `in-progress.json` lock, results path, evidence path, and public signal. Resume an unexpired lock only when its job and lock IDs match the saved checkpoint and account ownership is verified. If the lock is expired but the inbox and job record still identify that same job as `assigned`, acquire it by atomically replacing it with a fresh lock ID; never reuse the expired ID. A new chat/account may do this without the old local checkpoint, but must create a fresh local run state. The non-forced update determines the winner; after a conflict, reread and proceed only if the live lock matches this invocation. Workers never change job status or delete the lock.

Recovery follows the publication stages. First inspect the live assignment, job result, current lock, private result path, `temp` evidence path, and public signal. If the candidate checkpoint is missing or incomplete, resume that publication from accessible digest-verified local files, an attached package, or the exact private files already present; do not stop merely because another invocation's local directory is unavailable. If evidence is already committed but candidates are not, complete the candidate publication under the current lock, then proceed to the signal only when both private refs are confirmed. If the candidate checkpoint exists without evidence or signal, fetch and rehash the files, then run or resume full static and Chromium QA against those exact bytes; allow a correction/reupload only while no evidence manifest or signal exists. Once full QA passes, freeze the candidate bytes and publish evidence whose records match those digests. If candidates and a valid evidence package are committed but the signal is absent, verify the package against its manifest and send only the missing nonce. If no reusable artifacts exist, start a fresh local run under the same live assignment after validating or acquiring the current lock. A pending/missing publication stage by itself is not an operator-reconciliation condition: resume the missing stage, or deliver the available local package as `PARTIAL` if it cannot be completed in this invocation. Escalate only when live records conflict, candidate/evidence digests disagree after evidence publication, signal acceptance remains uncertain after a ref read, or the job is already complete. Never regenerate or overwrite a finalized candidate set merely because a later evidence or signal publication failed.

Mark an inaccessible prior local run `INCOMPLETE / NOT RESUMABLE`; after acquiring the current assignment's lock, create a fresh run ID and output directory. If a provisional candidate checkpoint exists under an expired lock's old results path, it may be used as read-only source input: fetch and rehash all three files, copy their exact bytes to the new lock's results path, and rerun full QA under the new lock. Do not reuse old evidence or claim old QA as current. Do not dispatch or choose another job from the worker. If the assignment changed, an unexpired lock belongs to another account, or publication state is uncertain, make no production write. A simulation always starts as a fresh local run and remains governed by its simulation contract.

- Keep Python work in short, phase-specific cells. After a transient service error, do not replay the failed large cell. Make at most one bounded recovery attempt with a fresh, minimal Python cell when the tool is available again. The probe should only confirm execution and basic filesystem access to the already-approved run directory; do not rerun source research, regenerate successful candidates, repeat the output-storage canary, or repeat a capability probe that completed successfully. A fresh production invocation is different from an in-run retry: it performs its own single current preflight and does not rely on the prior invocation's error or retry count.
- Classify explicit account usage caps separately from transient service errors. If the service says the account has reached a quota and names or implies a reset window, do not retry Python during that window and do not route the work through another worker or executor to bypass the cap. Because the runtime/output gate has not passed, do not acquire or replace a lock and make no production writes. Leave the assigned job and any existing lock untouched. Report the actual quota message and queue state; the normal scheduled workflow will encounter the still-available assignment after capabilities return. Do not call a failed momentary service rate limit a quota cap unless the service actually reports a cap/reset window.
- When the exact directory is still accessible in the same runtime, reuse the same run ID and output directory; never create a second directory solely because the notebook kernel or service recovered. If the kernel reset, re-import dependencies and reconstruct state from saved files; do not assume notebook variables survived. If the directory is missing or unreadable, do not silently substitute another path under the old run ID: follow the production-restart rule above or stop before production writes when its conditions are not met.
- Maintain `evidence/run-state.json` as a small checkpoint, updating it after each completed phase and each candidate write/QA unit. Record `run_id`, job and lock IDs, last completed phase, candidate and screenshot paths/byte counts/SHA-256 values, candidate publication state, and each check unit's candidate digest, viewport, check IDs, status, result path, and completion time. Use `PASS`, `FAIL`, `BLOCKED`, or `INTERRUPTED`; never infer a pass from a missing result. For a harness or GitHub error, preserve the error type/message and traceback or tool response, expected/actual blob IDs when relevant, and the next recovery action. A checkpoint never turns an interrupted or unrun check into PASS.
- Once Python is available, verify the checkpoint and re-hash saved candidates/screenshots before resuming. Resume the first incomplete phase and only the interrupted or digest-invalid QA units; keep completed, digest-matched evidence. Do not repeat source research, regenerate a candidate, or rerun a completed viewport check unless its input digest changed or the saved result is missing/invalid.
- If the one recovery probe also fails or the service remains unavailable, stop only the Python-dependent work that cannot proceed. Continue every remaining task supported by the available tools, including source notes, GitHub reads/writes already authorized, packaging of saved files, and reporting. Deliver every existing verified file; do not claim a missing or unverified artifact. Report the exact last completed phase, the same run directory, complete versus interrupted artifacts/checks, and the next resumable phase. Do not loop retries or use another executor to bypass an explicit account cap. A completed check that actually reports Python/Playwright/Chromium unavailable follows the normal degraded-capability rules below, not this transient-recovery path.

If a separate packaging, archive, or file-preparation tool is unavailable, this does not block a required upload: use the existing saved files and the direct per-file raw-byte-to-`create_blob` procedure in [the evidence contract](evidence-contracts.md), including a separate upload of `manifest.json`. Do not wait for a bundle-building tool or ask the user to send another request. If the Python/data-analysis service itself is unavailable, follow the bounded recovery above; do not claim that an unattempted upload failed.

For resilience to cell timeouts, separate generation, static validation, and browser QA into bounded batches. Generate and save one candidate at a time, then verify its saved bytes before proceeding. Prefer one candidate and one viewport/check group per cell; never combine all candidates, all viewports, repairs, and evidence packaging into one long cell. Save each check result and screenshot immediately and checkpoint before the next unit. Use `try/finally` for browser closure and checkpoint only after the associated output has been verified. A failure in one unit must not discard results already saved for other candidates or viewports.

### GitHub publication response handling

#### Required upload diagnosis and recovery

Use this short decision procedure for every required candidate and evidence
file. The exact-byte preparation and blob-identity rules in
[`evidence-contracts.md`](evidence-contracts.md) are authoritative.

1. **Prepare and transfer the real file.** Read the finalized saved file as raw
   bytes, calculate byte count, SHA-256, and expected Git blob SHA, then
   base64-encode that same byte buffer and verify a strict local round-trip.
   Python reads the file; GitHub does not need local filesystem access. When
   `create_blob` accepts `content` with base64 encoding, expose the complete
   payload in the intermediate Python tool result and immediately pass that
   exact value unchanged as the GitHub argument. This is the supported
   pathless handoff. For candidates, make the real upload immediately after
   the minimum pre-upload gate and before full browser QA.
2. **Do not stop at anticipated limitations.** Do not reject a payload based
   on a presumed size, shortened preview, absent path parameter, or separate
   Python/GitHub environments. Do not label a file `NOT ATTEMPTED` until the
   exact handoff was tried. If the call returns an error, missing SHA, or
   mismatched SHA, preserve the actual response and make one corrected retry
   from the saved bytes as specified in the evidence contract.
3. **Use another bridge only after a demonstrated failure.** If the schema
   lacks `content`, or the actual handoff/call demonstrates a payload or
   transport limit, check for a documented, already-authorized raw-byte Git
   Data API client or Git CLI route. Never search for, print, copy, or ask the
   user to supply credentials. Do not switch to text conversion, the Contents
   API, another worker/executor, or an undocumented bridge. Record the exact
   evidence. If no supported route remains after the concrete attempt and
   bounded recovery, mark only that file `BLOCKED` and continue independent
   safe work; do not call it a GitHub rejection unless GitHub returned one.
4. **Separate attempted from unattempted.** In the checkpoint, record each
   file's path, raw byte count, SHA-256, expected blob SHA, transfer method,
   attempt number, whether a tool call was actually issued, exact response or
   exception, returned blob SHA, and status. Use `NOT ATTEMPTED` only when no
   call was issued; include the concrete reason. Never report only “transfer
   failed,” “tool unavailable,” or “could not publish.” Do not include
   base64 or credentials in the checkpoint or user-facing report.
5. **Continue by phase.** A candidate-upload failure does not cancel full QA
   against the frozen local bytes, evidence preparation, or the remaining
   independent uploads. Record candidate checkpoint status before starting
   full QA. Attempt evidence publication after full QA passes even if the
   candidate checkpoint is still pending, while the live lock authorizes the
   write. Do not create an incomplete required tree or send the nonce until
   both complete private ref updates have succeeded and QA is `PASS`.
6. **Respect the lock boundary.** Recheck the same assignment and lock before
   each private ref update. The lock has no renewal; once expired or replaced,
   stop production writes and continue only local QA, packaging, and reporting.
   Resume publication only after rereading live state and obtaining a valid
   lock under the lock protocol.

An actual GitHub failure, a runtime handoff limitation, a local encoding
mismatch, and an unattempted call are different conditions; preserve the
evidence needed to tell them apart. A later continuation should resume the
first incomplete checkpointed phase, not repeat successful generation or QA.

For raw-byte preparation, exact tool handoff, blob identity, complete-tree construction, and non-forced ref updates, follow the single authoritative procedure in [the evidence contract](evidence-contracts.md). Do not read blobs back. Read a ref only after a conflict or ambiguous timeout. Keep base64 out of user-facing chat; it may appear only in the intermediate tool result needed for the GitHub argument.

If a completed capability check establishes that Python or Chromium is unavailable, continue only the work that the remaining capabilities support. If files can still be written, generate and deliver them with unsupported exact-byte or browser checks marked BLOCKED and an appropriate PARTIAL/BLOCKED status; do not infer a pass. If the analysis service itself transiently errors, use the recovery procedure above before deciding that a capability is unavailable. If output storage is blocked, stop before source research and generation. Never infer a browser pass from HTML source or screenshots from another session.

## Native QA implementation

Write a compact Python cell in the active session using standard-library HTML parsing and installed Playwright. The cell must consume the exact saved HTML bytes, verify their hash before and after QA, and emit per-candidate results. It must not import repository scripts or require files from Codex. The complete required check set is in [QA requirements](qa-requirements.md).

### Cell construction and harness failure rules

- Do not interpolate raw CSS or JavaScript with Python `str.format()`, f-strings, or the `%` operator. CSS braces collide with brace formatting, and CSS percentages/media-query values such as `100%`, `50%`, or `6vw` collide with percent formatting (for example, `%(ink)s`), causing `KeyError`, `TypeError`, or corrupted output. Prefer plain triple-quoted strings with narrowly scoped sentinel replacement (for example, replace a unique `__INK__` token), or a safe dedicated serializer. Each sentinel must occur exactly once across the entire template, including comments; do not repeat placeholder text in explanatory comments. Assert every sentinel occurs exactly once before replacement and none remain afterward.
- Smoke-test each shared CSS builder with a representative palette before assembling candidate documents. Confirm it returns a string, all palette sentinels were replaced, and literal CSS percentage values and responsive declarations remain intact.
- Build long HTML fragments with triple-quoted templates or small functions that return complete fragments; avoid giant single-quoted concatenations where ordinary apostrophes in business copy can terminate a string. When source code itself is assembled as text for `exec`, call `compile(source, filename, "exec")` before executing it. On a `SyntaxError`, stop before writing candidate files and repair the quoting in the generator.
- When building Python source text for `compile()`, ensure the string contains real newline characters between source lines. Do not write doubled escapes such as `"\\n"` when you intend a line break; that produces literal backslash-plus-`n` in the source and can raise `SyntaxError: unexpected character after line continuation character`. Prefer a triple-quoted source literal:

  ```python
  smoke_source = """def compile_probe(value):
      return value.strip()
  """
  compiled = compile(smoke_source, "<generator-smoke>", "exec")
  namespace = {}
  exec(compiled, namespace)
  assert namespace["compile_probe"](" ok ") == "ok"
  ```

  Also write quotes intended for generated source literally; do not leave escaped quote sequences such as `\\\"` in compiled text. Prefer defining helpers directly in the notebook cell when source-string compilation is unnecessary. Compile and execute the small helper smoke fixture before candidate generation or QA.
- Build and validate all three candidate strings before writing any candidate file. If generation raises, stop only cells that depend on its missing result; do not continue with stale notebook variables or partial files. Repair the generator within its bounded retries and rerun from a clean state. If one candidate still cannot be generated, preserve and deliver any independently completed candidate files and the exact error; do not claim a complete three-candidate set or abandon unrelated source, QA, and reporting work.
- Avoid late template-patch cascades. Put correct template-specific markup in the original fragment builder instead of mutating finished HTML/CSS through layers of ad hoc `.replace()` calls. If a narrow replacement is necessary, put old/new fragments in clearly delimited triple-quoted or double-quoted variables, assert the old fragment occurs exactly once, and assert the replacement actually changes the source. A no-op replacement is not a repair. Do not save or hash final candidates until all three complete documents have been built and validated in memory.
- Keep path construction typed: use `folder / ("contact-" + key + ".png")` or `folder / f"contact-{key}.png"`; never concatenate a `Path` with a string. Smoke-test generated output paths before the browser loop.
- Prefer defining QA helpers and the function that uses them together in the same cell. If dynamically compiling/executing a function, explicitly populate its execution namespace with every required dependency and check those names before calling it; otherwise a helper defined in the notebook may be missing from the function's globals. Avoid `inspect.getsource()`/recompilation for routine retries. Parse JavaScript-returned objects by field (for example, pass `item["color"]` to a color parser that accepts strings), not by passing the entire result mapping. Make helpers reject unsupported input types with a clear unavailable result instead of leaking an opaque `TypeError`.
- Keep Python QA checks syntactically simple. Define per-template marker lists separately, compute values such as `template_signature_ok` in named variables, then assemble the `checks` dictionary from those variables. Avoid deeply nested dict literals, inline conditional expressions, or parentheses around dictionary lookups inside a large dictionary; these are easy to leave unbalanced. Use multiline expressions with one check per entry. If a cell raises `SyntaxError`, none of that cell executed, so do not consume or report variables it was supposed to create.
- Keep the candidate QA cell readable enough to audit before execution. Build the per-template signature mapping separately, then compute `signature_ok = all(marker in html for marker in template_markers[slot])`; do not inline a three-template dictionary lookup inside the large `stat`/`checks` literal. Call `compile()` on generated Python source before `exec()` where source is assembled dynamically. A syntax error means that cell did not run.
- Treat an exact-string patch with zero matches as stale input, not as a candidate failure. Do not keep retrying a replacement map copied from an earlier run. Re-read the current source-derived asset inventory, compare actual URLs and IDs, then regenerate the mapping from those observed values. If an expected URL is absent or ambiguous, stop that patch and resolve the current mapping before changing HTML.
- Treat the QA harness as code that must be validated too. Construct the browser evaluator as one complete JavaScript expression, run a syntax smoke check (for example, `new Function("return (" + expression + ")")`) and execute it against a minimal fixture that matches the selectors and computed-style conditions the expression expects. Syntax compilation alone will not catch an undefined identifier such as returning `cta` when the variable is named `ctas`; execution must catch that. Retain the fixture result before assertions, validate its object shape and value types, then assert expected behavior with diagnostic messages containing the actual result. A failed smoke assertion is a harness/fixture failure, not a candidate failure; inspect the expression and returned values before changing the fixture or retrying. Confirm missing elements and unparseable colors return explicit unavailable values rather than throwing. Only then run the full candidate matrix.
- Make computed-style parsing defensive. Color parsing, luminance, and contrast helpers must return an explicit unavailable result for unsupported, transparent, or malformed colors; never dereference a null parse result. An unmeasurable required contrast check is a check failure, but it must be reported as such rather than crashing the evaluator.
- Make geometry helpers defensive too. A missing element or unavailable rectangle must return an explicit `missing`/`unmeasurable` result; never subscript or destructure `None`. The check layer then classifies a missing required element as a candidate failure and an optional/unmeasurable metric as blocked, with selector and reason recorded.
- Catch and record errors per candidate and viewport so one bad evaluation does not erase earlier results. Distinguish `harness_error` (Python/JavaScript construction, syntax, or evaluator exception) from `candidate_check_failure` (a successfully executed check that found a violation). A harness error is not evidence that a candidate failed or passed. Repair the harness and rerun every affected candidate/viewport check before assigning the final QA status.
- If a cell fails, stop only the work that depends on its missing result. Never present output from a later cell that relied on missing, stale, or partially initialized variables as current-run evidence. Do not rerun the same deterministic failure unchanged; inspect the traceback and inputs, change the harness or correct the stale input, syntax-check/smoke-test the change, then rerun the affected checks. If the same harness exception persists after the allowed correction and rerun, mark only that affected check unit `BLOCKED`/`INTERRUPTED`; do not repeat it unchanged. Continue all other candidates, viewports, and check groups that do not depend on the failed unit, preserve completed evidence, and deliver an accurate partial report. Do not claim `native_qa_status: PASS` or send a nonce while any required check is incomplete.
- Treat `asyncio.CancelledError` or a notebook execution cancellation as an interrupted/incomplete run, not a candidate failure or pass. Ensure browser cleanup is in `finally`; mark the affected matrix incomplete and rerun it only after correcting the cause or splitting an oversized run into bounded candidate/viewport batches. Optional screenshot uploads may be reported as best-effort and unverified; they are not required in the manifest and must not block the evidence commit or nonce.

Use `page.set_content(exact_html)` when it works. If the environment cannot render the exact bytes, report rendered checks unavailable; do not silently test a reconstructed or different file. Capture and save one desktop and one mobile viewport screenshot for every candidate when supported, plus focused contact-section screenshots when a source form exists. Inspect screenshot pixels only when the session actually exposes them. Missing-remote-image screenshots are layout evidence only.

## Known Wix image limitation

This ChatGPT runtime has previously discovered Wix image URLs but failed to display or load their pixels through the tested image-open and Chromium paths. Follow [image policy](image-policy.md): do not repeat thumbnail, DNS, HTTP, APIRequestContext, or Chromium image probes for the same runtime profile unless capabilities materially change or the user asks for a diagnostic. Do not ask the user to reconfirm this limitation. Keep canonical source URLs in production HTML, use alt text and source context only as relevance hints, and report image-content status as UNVERIFIED. This does not block the native structural/layout QA pass.

## Result vocabulary

- `native_qa_status: PASS`: all required exact-byte static checks and all available required desktop, tablet contact-layout, and mobile browser checks pass for all three final files.
- `native_qa_status: FAIL`: an executed required check fails after the allowed repair/retest cycle.
- `native_qa_status: PARTIAL`: generation and static checks pass, but a required browser capability is unavailable.
- `native_qa_status: BLOCKED`: exact candidate bytes cannot be read or the required checks cannot be run at all.
- `image_content_status: UNVERIFIED`: image pixels, relevance, crop, original resolution, or reuse terms were not established. This is informational and never blocks native QA.

Do not report a separate official-suite, full-parity, or external-review status. Those checks are outside this skill's ChatGPT-native QA scope.
