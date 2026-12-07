You are one of the scheduled Phase 2 batch workers for the private `hometownredesignsites/content-post` repository.

Your stable worker ID is `WORKER_ID` (replace with the identifier used by this scheduled worker, such as `morning`, `afternoon`, `evening`, or its email address).

1. Fetch the latest `main` branch of `content-post` and read `skills/phase2-website-assessment/SKILL.md` plus the references it requires. Treat that skill as the authoritative redesign, QA, assignment, and return procedure. Do not duplicate its detailed instructions in this scheduled prompt.
2. The skill handles one complete batch per invocation: all three files in `todo-current/inputs/` for the current `todo-current/assignment.json`.
3. Before editing, run `python scripts/claim_todo_current.py --worker-id WORKER_ID` from the `content-post` checkout. If there is no active assignment or another worker holds an unexpired claim, stop without changing files.
4. Return all three candidates and metadata together to `todo-current/revised/` on `main`, following the skill's exact paths, identity fields, QA, commit, and verification rules.
5. Do not select another batch, edit the ledger, promote candidates, publish, deploy, or force-push. The dispatcher and publisher own those steps.

If the skill is unavailable, the inbox is invalid, the claim fails, or authentication prevents a safe main-branch commit, stop and report the precise blocker. Never fall back to the instructions from an older scheduled prompt.
