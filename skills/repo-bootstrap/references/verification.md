# Verification checklist

Run each item and record the result in the PR. "Not run" is a valid answer; "assumed" is not.

- [ ] `ctd-doctor` exits 0 (or each finding is listed with a reason)
- [ ] The repo's own check command (`bash tool/check.sh` or equivalent) passes
- [ ] `pre-commit run --all-files` passes; `pre-commit install` was run for all three hook types
- [ ] A throwaway commit with a bad subject is refused by the commit-msg hook, and a bad branch name by the branch hook (then discarded)
- [ ] The secret scan runs from a commit (hook output seen), and CI runs it
- [ ] `git ls-files` shows none of the deleted kit; `grep -rn` for each deleted path and for `scripts/` finds no stale reference
- [ ] Every workflow validates (zizmor with `.github/zizmor.yml`), reusable workflows are called by major tag, third-party actions pinned by SHA
- [ ] Public repo: tests run on `pull_request`, and the PR's own run is green
- [ ] `mise.toml` pins match what CI installs; no tool version appears in two places
- [ ] CLAUDE.md contains no convention the harness already states, and every command in it still works
- [ ] Issue forms, PR template, SECURITY.md, CONTRIBUTING.md: local copies exist only with a stated reason
- [ ] The PR title follows the commit convention, the branch is `chore/...`, and the merge will be a merge commit
- [ ] The diff shows no secrets, `.env` files or hand-edited generated files
