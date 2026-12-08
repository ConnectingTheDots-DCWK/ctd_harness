# Regenerate and diff in CI

Any repository with generated code or generated test data can hold it with one job. Pin the generator version through the repository's usual pin file.

```yaml
jobs:
  generated:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: ./tool/regenerate.sh
      - name: Fail on drift
        run: git diff --exit-code --stat
```

Notes:

- `tool/regenerate.sh` is the single entry point; developers run the same script locally.
- Untracked outputs are caught by also running `git status --porcelain` and failing when it prints anything.
- Generated files are listed in `.gitattributes` as `linguist-generated` so review tools collapse them.
- Add the fixture digest check as a second step when fixtures are consumed by other repositories.
