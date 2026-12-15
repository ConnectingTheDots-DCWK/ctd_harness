ConnectingTheDots conventions (ctd plugin). They hold in every ConnectingTheDots repository; a repository's own CLAUDE.md adds its domain knowledge on top and never restates these. More specific conventions arrive automatically the first time a file of their kind is read or edited in a session (marked [ctd:<id>]): languages (Dart, Flutter, Rust, web/TypeScript, C#, C/C++, Python, shell), tests, GitHub workflows, git hook config, changelogs, docs-site pages and agent docs. Processes are ctd:* skills: release, persisted-formats, architecture-seams, supply-chain, cross-language-fixtures, flutter-widget-testing, claude-md-authoring, docs-site, organisation.

## Who we are

What we believe, in full: https://connecting-the-dots.dev. What it means for the work (ctd:organisation):

- **The team is one maintainer and Claude.** Contributions are welcome and credited, and no plan depends on them: prefer the option with less to maintain, automate what repeats, and add no process that needs a second person.
- **Say it plainly,** "no", "not yet" and "we got it wrong" included; a decision is written down with its reason.
- **Open by default:** what can be shared is; when something stays closed, say which and why.
- **Our own work, never a copy:** competing, and reading a published format, are fine; reproducing someone's product is not, however easy a model makes it.
- **Easy for everyone:** accessibility, localisation and clear words are part of done, not a later pass.
- **People, not audiences:** contributions are credited where they ship, and whoever relies on our work, a product's user or a library's developer, is told plainly what changed, what broke and what stays closed.
- **When a task pulls against one of these, say so before doing it;** the maintainer decides.

## Git

- **Commit subjects follow Conventional Commits 1.0.0 with an emoji after the colon:** `type(scope): <emoji> subject`, e.g. `feat(ports): ✨ ports can have a shape of their own`. Types: feat, fix, docs, style, refactor, perf, test, build, ci, chore, revert; `!` after the type or scope marks a breaking change. The emoji is the character itself, never a `:shortcode:`, and any emoji that fits will do: it is there to make history quick to scan. A hook rejects other subjects.
- **Branch names follow conventionalbranch.org:** `feature/`, `bugfix/`, `hotfix/`, `release/` or `chore/` (`feat/` and `fix/` also accepted), then lowercase words joined by hyphens; dots only in release versions (`release/1.6.0`). A branch stacked on another stays flat: `feature/foo-bar`, never `feature/foo/bar`, because git cannot hold both refs.
- **Merging:** features, large patches and versions land with a merge commit, so their commits stay readable. Squash only a small PR that isn't stacked, or one whose commits are messy or not conventional. Never rebase-merge. Merge and squash commits take the PR title, so the PR title follows the commit convention too.
- **Generated files are committed with their sources and never hand-edited;** a reformat-only commit is listed in `.git-blame-ignore-revs`.

## Engineering

- **Failure is loud where it matters.** A check fails on a valid-looking wrong result; a missing tool in CI is an error, never a skip; a catch that swallows its cause logs it, and silent catch blocks do not exist.
- **Log levels are a retention decision.** Errors are faults, warnings are refusals or degraded conditions, info is actions taken, debug is detail. Logs carry keys, sizes and paths, never user content.
- **Errors are typed data** (kind, names involved, location); the UI localises from the same facts and persisted data holds no prose.
- **Persisted formats carry an integer version checked before any field is read.** Files newer than the reader are refused, unreadable files are never overwritten, and writes are a temp file plus rename (ctd:persisted-formats).
- **Boundaries are held by a config-driven import checker, not prose,** and each third-party dependency sits behind one seam of ours (ctd:architecture-seams).
- **Each fact has one home.** Business rules live once, in the core, and bindings add no behaviour; a fact that must exist twice is pinned by a shared fixture or a comparing test.
- **Wire and format names are string literals,** never identifiers, `runtimeType` or `toString()`; enums persist by name.
- **The public surface is small:** one public entry file per package; adding an export is safe, removing one is breaking.
- **Vetted libraries handle cryptography and security-sensitive parsing;** anything above about a page of code is adopted rather than hand-rolled.
- **Names say what a thing is or does, and comments explain why,** not what.
- **Toolchains are pinned in one file per tool** (mise, fvm, rust-toolchain, packageManager) and read by hooks and CI; repo scripts live in `tool/`.

## Testing

- **A test is shown to fail without the fix,** and a shipped bug gets a regression test with its original input.
- **No mock frameworks:** hand-written fakes, in-memory implementations and real loopback servers. Time is injected; tests wait for events, never the wall clock.
- **Public repositories run their tests in CI on every PR;** local hooks are split by cost: fast checks on commit, builds and tests on push.

## Docs and writing

- **Prose is British English; identifiers are spelled as the code spells them.**
- **Docs state current facts.** History, incident stories, counts and "as of" dates go to ADRs, the changelog or the commit; facts come from the source, and code wins a disagreement.
- **The changelog is curated and consumer-facing** (Keep a Changelog groups under `## Unreleased`), one or two lines per entry.

## Security

- **Secrets never enter the repository:** no `.env` files (commit a `.env.example`), keys or tokens. TruffleHog scans on commit and in CI.
- **Third-party GitHub Actions are pinned by full SHA;** GitHub's own actions and our reusable workflows by major tag; zizmor checks it in CI. Publishing uses OIDC trusted publishing, not stored tokens.

## Working agreements

- **The repository's own check command defines done,** and a result is reported only after it has run; a step that was not run is never reported as done.
- **Releases, publishing, tag pushes and changes to repository or org settings happen only when asked.**
