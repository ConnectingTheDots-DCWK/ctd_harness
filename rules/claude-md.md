Agent documents (CLAUDE.md, AGENTS.md, skills) in ConnectingTheDots repositories. They are loaded into context, so every line is paid for on every task that loads it.

## Scope

- **A repository's CLAUDE.md holds domain and product knowledge only.** Generic conventions (git, testing, language style, workflows) live in the ctd plugin and are not restated; a repo says "follows ctd" at most once, in the root.
- **Documents are sharded hierarchically.** The root is an index plus repo-wide facts; each module or package keeps its own CLAUDE.md beside its code, loaded only when files there are touched. A decision lives in the one owning file, and other files link to it.
- **A module note sits where its code is edited, because a CLAUDE.md loads only for files in its own subtree.** With an `include/` + `src/` split it goes beside the sources (`src/<module>/CLAUDE.md`), and `include/<project>/<module>/CLAUDE.md` is a single import line (`@../../../src/<module>/CLAUDE.md`), so a header edit loads it too. A CLAUDE.md in a directory that holds no code never loads.
- **Link the authority instead of copying it.** State the local half and point to the owning ADR, spec, module or config file; say what the file deliberately does not repeat.
- **Links are marked mandatory or optional, and point one way, to the owner.** Mutual links make one change chain-load several files.
- **No CLAUDE.md under a directory a framework publishes or routes** (pages, public, static); it goes in the nearest unpublished parent. It is also excluded from published packages, because README is for consumers.
- **Machine-specific notes stay out of shared files.** Paths, local installs and hardware quirks belong in user-level memory or local settings.

## Size caps

- **Root: at most 100 lines or about 5 KB.** It is loaded every session, so it is a tax on every task.
- **Module: at most 150 lines or about 8 KB.** Above this, split by feature or subdirectory; a file near the cap is a sign to shard, not to compress further.
- **Package or leaf: at most 80 lines or about 4 KB.** A small, well-bounded unit is the size model.
- **`ctd-lint-claude-md` picks the cap from the location:** root at the repository root, package where the directory holds a manifest (`pubspec.yaml`, `Cargo.toml`, `package.json`, `pyproject.toml`, `*.csproj`), module otherwise. A directory whose manifest only builds tooling (a docs site's `package.json` inside a larger area) declares `<!-- ctd-kind: module -->` in its first five lines.
- **A paragraph is at most about 80 words, and a table row one line plus a pointer.** Long rows are a second document hiding in a table.
- **A file over 150 lines opens with a short block of its key rules.** Caps are enforced by a line-count check in CI or pre-commit, not by review.

## Skeleton

- **Every module file opens with a header:** title, one sentence of scope naming the directory, a pointer to the root, and a "See also" list of siblings with the reason for each.
- **The body follows a fixed order:** what is here, boundary (what it knows nothing about and where that belongs), rules, traps, check command. Sections are titled by the rule or fact, not by the file.
- **The root holds:** purpose, a short routing list (path to one-sentence scope, plus a cross-area reading list mapping change types to file sets), the verify block, and repo-wide facts. Layout tables that the directory listing already gives are generated or omitted.
- **A refusal is phrased "X can, and must not be asked to".** "X cannot" reads as a limitation to fix.
- **Declined features and rejected alternatives get a "Not here, and why" list** of one line each, so they are not re-proposed.

## Rules and traps

- **A rule is a bold lead sentence, one line of why, and the guard.** The guard is the test, lint or hook that fails when the rule breaks, named by path; a rule checked only by hand says "manual".
- **Prefer a hook, lint or permission rule to prose.** Anything a tool can enforce is enforced there, and the prose shrinks to a pointer.
- **A trap is symptom, verified cause, fix, guard test**, in four lines at most. The story of how it was found belongs in the commit, an ADR or a code comment.
- **Deliberate oddities are marked in the code and in the note, and pinned by a test.** A seam comment in code names where a tidy-up would break something.
- **A second list is never kept.** Vocabularies are derived from what parses them, and a test compares copies to the source.

## What does not belong

- **No history.** Incident narratives, "built in wave N", migration stubs ("X is now Y's") and release-state status lines are deleted; decisions and their rejected alternatives live in ADRs and the changelog.
- **No perishable facts.** Counts, version numbers and "as of" dates in prose rot; link the file that is the authority, or generate the value.
- **A time-bound external fact uses one form:** "verified on <date>; re-check when <trigger>". Without a trigger it is not recorded.
- **Issue references are repo-qualified** (`org/repo#123`); a bare number is ambiguous.
- **Per-module test inventories are dropped or generated.** Rule-to-test references on the rule itself are kept, since they move with the rule.
- **Prose is British English and identifiers are spelled as the code spells them.** No emoji in agent documents.

## Skills

- **A repeatable process is a skill, not a CLAUDE.md section.** CLAUDE.md states facts; the skill states ordered steps.
- **A skill description is one sentence of what and one of when, about 30 words,** because every description is listed in every session. The body stays short, and detail loads from `references/` on demand.
- **A skill never ticks a step that was not run, and chains to other skills by name.**
