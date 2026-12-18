# PR review: posting and PR types

## Posting the review (step 5)

````json
{
  "commit_id": "<HEAD_SHA>",
  "event": "REQUEST_CHANGES",
  "body": "Summary: adds CSV export. One blocker (unescaped delimiter), one major (no limit on export size). Tests and verification: ran pytest tests/export -q, 14 passed.",
  "comments": [
    {
      "path": "app/export/csv.py",
      "line": 42,
      "side": "RIGHT",
      "body": "blocker: Fields containing commas are written unquoted, so a name like \"Smith, J\" shifts every later column. Use csv.writer with QUOTE_MINIMAL.\n```suggestion\n    writer = csv.writer(out, quoting=csv.QUOTE_MINIMAL)\n```"
    }
  ]
}
````
```bash
gh api "repos/{owner}/{repo}/pulls/$N/reviews" --method POST --input review.json
```
- An inline comment must target a line inside GitHub's diff hunks (check with `git diff "$MERGE_BASE..$HEAD_SHA" -- <path>` at the default context); a comment on any other line makes GitHub reject the whole review (HTTP 422), so put remarks about other lines in the body.
- `body` is required for `REQUEST_CHANGES` and `COMMENT`. Nobody can approve or request changes on their own PR.
- An agent posting on a human's behalf uses `"event": "COMMENT"` and states its recommended verdict in the body.
- Omit `event` to leave the review pending (visible only to you; one pending review per reviewer per PR) and submit it in the web UI or with `gh api "repos/{owner}/{repo}/pulls/$N/reviews/$REVIEW_ID/events" --method POST -f event=COMMENT -f body="..."`. A summary-only review can use `gh pr review "$N" --request-changes --body-file review.md` (or `--approve`, `--comment`).

## Running PR code safely

- Before running anything, read the changes to build and test entry points: package manifests and lifecycle scripts (`postinstall`), `Makefile`, test configuration and fixtures (`conftest.py`), CI files and container files. These run as soon as you install or test.
- Run code from a fork, an unknown author or an unreviewed dependency change only in a disposable container or VM with no credentials: unset `GH_TOKEN`, `GITHUB_TOKEN` and cloud credential variables, do not mount `~/.ssh`, `~/.aws`, `~/.config/gcloud` or `~/.kube`, and allow no access to production or shared networks.
- Never run PR code with production credentials or against shared environments.


## Special PR types

| PR type | What to check |
| --- | --- |
| Dependency bump | Changelog of the dependency for breaking changes and security fixes; lockfile changes match the manifest; licence unchanged; CI including integration tests green |
| Generated code, lockfiles, snapshots | The generator input changed accordingly and regeneration is reproducible; do not review generated lines one by one |
| Database migration | Backward compatible with the running version (expand and contract), lock and runtime on production-sized data, rollback path (`ccs-database-design`) |
| Infrastructure (Terraform, Kubernetes) | The plan output attached to the PR, destroy or replace actions, IAM widening, cost (`ccs-terraform`, `ccs-containers-kubernetes`) |
| CI or pipeline change (`.github/workflows`, pipeline files) | Triggers such as `pull_request_target` or `workflow_run` that run fork code with secrets, widened `permissions:`, secrets echoed or passed to new steps, third-party actions pinned to a full commit SHA (`ccs-ci-cd`) |
| Security fix | Reproduce the issue before and after; add a regression test; a second reviewer (`ccs-security-reviewer` agent for a first pass) |
| Large mechanical change (rename, formatter) | The command that produced it is in the description; rerun it and compare; review the non-mechanical remainder separately |
| Revert | The revert is clean (`git revert` of the named commit) and the reason is in the description |
| Hotfix | Smallest possible change, a test, and a follow-up work item for the root cause |
| AI-authored | The extra checks in `ccs-code-review` ("Reviewing AI-generated code") and `ccs-critical-analysis` |


## More rationalizations

| Rationalization | Why it fails |
| --- | --- |
| "Posting comments as I go is faster" | Drip-fed comments interrupt the author repeatedly and arrive without a verdict |
| "It is only a dependency bump" | Dependency updates are a common route for breaking changes and supply-chain risk |
