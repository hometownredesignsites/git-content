# ChatGPT-native runtime and QA

This skill runs entirely in the active ChatGPT session. Its required QA is limited to checks that session can perform against the exact saved candidate bytes. Do not retrieve or reconstruct GitHub runner chunks, transfer repository scripts into Python Run, invoke the official 27-check suite, or depend on another person, app, or external service for a passing result.

## One-time session preflight

Before generation, check only the capabilities this run needs:

1. Can this session save the three HTML files and evidence to a downloadable output location? The first Python cell must be an isolated output preflight only; do not combine directory creation with imports or candidate-generation logic that could continue after a failure. Check the established downloadable root, create a fresh run-specific child directory and its `evidence/` subdirectory inside `try`, then create, read back, compare, and delete a canary file inside `evidence/`. Catch `OSError`/`PermissionError` from both `mkdir` and canary operations and print the blocked status to the chat; never try to write an error JSON into the denied directory. Do not reuse earlier run folders or try multiple sibling paths when the same root is denied. Use another path only if the runtime documents it as downloadable; never assume `/tmp` or the working directory is downloadable. If the exact artifact directory is not writable, stop before source research or candidate generation because the deliverables cannot be saved.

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
3. Is Playwright importable, and can it launch an installed Chromium? If the managed browser is missing, try an existing system Chromium executable once. Do not install packages or browsers.
4. Can Chromium accept the exact HTML using `page.set_content()`, set 1440×900 and 390×844 viewports for the full check set, measure contact layout at 768×900, and save screenshots?

Use the active notebook event loop correctly: `await main()` when it is already running; do not call `asyncio.run()` in a running loop. Prefer `async with async_playwright() as p:` so the Playwright manager is cleaned up by its context manager. Close the browser in a `finally` block, but do not additionally call `p.stop()` from that pattern. Read `browser.version` as the documented string property, without calling or awaiting it. Do not wait for network idle. Record the observed capabilities once in `evidence/native-qa.json`; do not repeat an executed capability preflight during the same run.

### Transient Python/analysis-service recovery

Distinguish a tool-service failure from a completed capability check. Messages such as `Analysis Errored`, an unavailable Python/data-analysis service, or a cell cancellation before it returns a result mean the check has **no result**; they do not prove Python or Chromium is unavailable and are not candidate failures.

Run directories and notebook files are local to the runtime that created them; they are not automatically shared across chats, accounts, workers, or fresh Python environments. Resume a prior run only when the current invocation can access and verify its exact directory and checkpoint. Never report historical paths, hashes, or checkpoint statuses as evidence for a new runtime.

For an interrupted **production** run whose local directory is unavailable, do not stop solely because that path is missing. First reread the live assignment, job record, heartbeat, results path, evidence path, and signal state. A matching heartbeat less than 60 minutes old may indicate another active invocation; stand down unless explicitly authorized recovery confirms the previous process stopped. A matching pulse at least 60 minutes old is expired: do not overwrite it or continue under its epoch. The hourly public dispatcher expires that claim, preserves attempt history, clears the stale mailbox, and issues a new higher epoch; reread and continue only under that current assignment. If the heartbeat is absent during the initial pickup lease, the first worker may acquire it; if it is absent after active work began, wait for dispatcher recovery. Do not directly change the job or assignment.

Recovery follows the publication stages. First inspect the live assignment, job result, private result path, `temp` evidence path, and public signal. If all three candidates exist and match their recorded digests, treat them as immutable and never upload over them. Fetch and rerun QA against those exact candidate bytes before continuing. If only the complete candidate set exists and there is no evidence manifest, signal, or job result, continue by publishing the missing evidence. If the complete candidate set and a valid evidence package exist but no signal or job result exists, verify the local/attached evidence against its manifest and compare its Git blob IDs to the current tree; preserve both commits and send only the missing nonce signal. If nothing was published, use accessible, digest-verified local artifacts or an attached package; otherwise start a fresh local run under the same live assignment. A partial candidate set, mismatched candidate/evidence bytes or blob IDs, a signal whose write outcome is uncertain, or a completed result requires operator reconciliation. Never regenerate or overwrite a complete candidate set merely because evidence or signal publication failed.

Mark an inaccessible prior local run `INCOMPLETE / NOT RESUMABLE`; create a fresh run ID and output directory in the current runtime, repeat the required output preflight, and resume from the first safe incomplete phase under the same live assignment. Keep the job ID, claim epoch, and worker ID exactly as currently assigned; do not dispatch, claim, release, increment the epoch, or reuse old local paths or hashes. If the assignment changed, the claim lease expired, the heartbeat is rejected/superseded, publication state is uncertain, or another worker may still be active, make no further production writes and report the exact condition for operator/dispatcher recovery. A simulation always starts as a fresh local run and remains governed by its simulation contract.

- Keep Python work in short, phase-specific cells. After a transient service error, do not replay the failed large cell. Make at most one bounded recovery attempt with a fresh, minimal Python cell when the tool is available again. The probe should only confirm execution and basic filesystem access to the already-approved run directory; do not rerun source research, regenerate successful candidates, repeat the output-storage canary, or repeat a capability probe that completed successfully.
- When the exact directory is still accessible in the same runtime, reuse the same run ID and output directory; never create a second directory solely because the notebook kernel or service recovered. If the kernel reset, re-import dependencies and reconstruct state from saved files; do not assume notebook variables survived. If the directory is missing or unreadable, do not silently substitute another path under the old run ID: follow the production-restart rule above or stop before production writes when its conditions are not met.
- Maintain `evidence/run-state.json` as a small checkpoint, updating it after each completed phase and each candidate write/QA batch. Record phase status, run ID, artifact paths and SHA-256 values, and the last completed candidate/viewport. A checkpoint never turns an interrupted or unrun check into PASS.
- Once Python is available, verify the checkpoint and re-hash saved candidates/screenshots before resuming. Resume only the first incomplete phase; rerun a check only if its input digest changed or its result was interrupted. Keep already completed, digest-matched evidence.
- If the one recovery probe also fails or the service remains unavailable, stop Python-dependent work cleanly. Report the exact last completed phase, the same run directory, which artifacts/checks are complete versus interrupted, and whether the run can resume. Do not claim downloadable deliverables that were not written and verified. Do not loop retries. A completed check that actually reports Python/Playwright/Chromium unavailable follows the normal degraded-capability rules below, not this transient-recovery path.

For resilience to cell timeouts, separate generation, static validation, and browser QA into bounded batches (prefer one candidate per cell; split viewport batches further if a run approaches the session limit). Save and verify each candidate before beginning its QA. Use `try/finally` for browser closure and checkpoint only after the associated output has been verified.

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
- Build and validate all three candidate strings before writing any candidate file. If generation raises, stop dependent cells; do not continue with stale notebook variables or partial files. After fixing the failing cell, rerun generation from a clean state and confirm all three candidates were created in the current run before QA.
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
- If a cell fails, stop the dependent workflow at that point. Never present output from a later cell that relied on missing, stale, or partially initialized variables as current-run evidence. Do not rerun the same deterministic failure unchanged; inspect the traceback and inputs, change the harness or correct the stale input, syntax-check/smoke-test the change, then rerun the affected checks. If the same harness exception persists, stop instead of repeating it.
- Treat `asyncio.CancelledError` or a notebook execution cancellation as an interrupted/incomplete run, not a candidate failure or pass. Ensure browser cleanup is in `finally`; mark the affected matrix incomplete and rerun it only after correcting the cause or splitting an oversized run into bounded candidate/viewport batches. Do not package partial screenshots or results as complete evidence.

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
