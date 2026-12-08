# Git Content

Git Content holds shared prompts and tooling for rebuilding business websites with Duck.ai and ChatGPT. This branch contains no live target rows or newly generated customer-site output; private input data and current results live in [`git-content-private`](https://github.com/hometownredesignsites/git-content-private). The public history cleanup removed legacy Duck.ai run files, Duck.ai source URL snapshots, and Duck.ai queue markers from all public branch histories. Legacy ChatGPT run files remain reachable in the public `chatgpt` history, and public Actions run records, GitHub caches, and fork copies are outside the cleanup.

## Branches

- [`main`](https://github.com/hometownredesignsites/git-content/tree/main) is the clean shared setup and default branch. It contains the reusable Duck.ai runner, prompts, browser checks, and documentation. It intentionally has no GitHub Actions workflow, target list, queue markers, or saved runs.
- [`duckai`](https://github.com/hometownredesignsites/git-content/tree/duckai) adds the Duck.ai GitHub Actions worker. It accepts opaque start markers from the private repo's local coordinator, processes one private target per run, and writes generated candidates and evidence to the private repo's `duckai` results branch. It does not commit target rows or generated site files here.
- [`chatgpt`](https://github.com/hometownredesignsites/git-content/tree/chatgpt) contains the legacy ChatGPT Action workflow and writes its provider results to the paired private `chatgpt` branch. The current external-worker intake and queue reconciler run from [`chatgpt-worker`](https://github.com/hometownredesignsites/git-content/tree/chatgpt-worker); that path reads eligible High/Medium sites from lead operations and queues work on the private `chatgpt-worker` branch without dispatching the legacy generator.

## Private Duck.ai workflow

Edit the CSV in `git-content-private` and run its local coordinator. The coordinator commits the CSV and target records privately on private `main`, sets provider-specific temporary Actions secrets for one row, and pushes an opaque marker to the matching public provider branch (`duckai` or `chatgpt`). Each public GitHub Actions worker reads its authoritative job record from private `main`, then writes candidate evidence and inlined HTML to the matching private provider branch under `results/<site-slug>/run-<workflow-id>-<attempt>/`. The ChatGPT worker seeks three automated passes within ten candidate attempts. Provider branches keep result commits separate, so provider workflows can write results concurrently. Publishing input batches to private `main` remains a single-writer step; submit one batch at a time. Rows within each provider are processed serially by its coordinator.

The public Actions run, timing, and opaque marker are visible. During processing, the target row is temporarily available to GitHub Actions and is sent to Duck.ai. Generated site files are persisted only in the private repository. Limit write access to trusted maintainers and only process data that may be handled by GitHub Actions and Duck.ai. See the private repository README for local setup and token permissions.

Automated browser and structural checks do not establish visual quality or factual accuracy; review generated pages before use.

## Documentation

- [`duckai_automation/README.md`](duckai_automation/README.md): provider setup, private workflow, inputs, and checks.
- [`duckai_automation/docs/workflow.md`](duckai_automation/docs/workflow.md): generation sequence, evidence, and private output layout.
