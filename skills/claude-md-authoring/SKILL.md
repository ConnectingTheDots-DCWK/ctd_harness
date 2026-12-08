---
name: claude-md-authoring
description: Write a new CLAUDE.md (root, module, package) or slim an oversized one. Use when creating, splitting, trimming or reviewing agent docs.
---

# Authoring and slimming CLAUDE.md

The conventions themselves (scope, caps, rule format) arrive with the ctd `claude-md` rule when a CLAUDE.md is touched. This skill is the procedure. Templates: `references/root.md`, `references/module.md`, `references/package.md`. Slimming detail: `references/slimming.md`.

State the step you are on, and never mark a step done that was not run.

## Writing a new file

1. Pick the level. Repo-wide fact: root. Knowledge about one module or feature: that module's file. A small bounded unit (package, crate): the package file. If a fact applies to two places, put it in the owner and link from the other.
2. Check the placement is loadable: the directory is not published or routed by a framework, and the file is excluded from published packages.
3. Copy the matching template from `references/` and fill only the sections that have content. An empty section is deleted, not left as a placeholder.
4. Write each rule as: bold lead sentence, one line of why, the guard (test, lint, hook path, or "manual"). If no guard exists and one is cheap, add it rather than more prose.
5. Link the authority (ADR, spec, config file, owning module) instead of restating it, and label each link mandatory or optional.
6. Run the size check (below). Over the cap means split or cut, not smaller type.
7. Update the root routing list or cross-area reading list if a new module file was added.

## Slimming an existing file

1. Measure first: `wc -lc` the file, and list its sections with sizes. Note the cap for its level.
2. Classify every section as generic, domain, history, or perishable (see `references/slimming.md`).
3. Generic (commits, branches, testing style, language style, release mechanics, toolchain use): check whether the ctd plugin already covers it by reading the plugin's `context/core.md` and the matching `rules/*.md`. If covered, delete it. If the plugin lacks a real org-wide rule, note it for the plugin maintainers rather than keeping a private copy.
4. History and incident stories: keep the rule and one line of why. Move the story to an ADR (decision and rejected alternatives), the changelog, or a code comment at the seam. Delete "wave N", migration stubs, status lines.
5. Perishable facts (counts, versions, "as of" dates): replace with a link to the authority or a generated value. Keep a time-bound external fact only as "verified on <date>; re-check when <trigger>".
6. Narrative: compress each paragraph to bold rule, one-line why, guard. Traps become symptom, cause, fix, guard.
7. Duplicates: when the same text appears in several files, keep it in the owner and link.
8. Replace prose with enforcement where a tool can do it: hook, lint, permission rule, CI check. Keep a pointer.
9. If still over the cap, shard: split by feature or subdirectory into new module files and route from the parent.
10. Re-measure, confirm links and named test paths resolve, and report before and after sizes plus what moved where.

## Size check

```sh
wc -lc path/to/CLAUDE.md
```

Caps: root 100 lines or 5 KB, module 150 lines or 8 KB, package 80 lines or 4 KB. Suggest adding this as a CI or pre-commit line-count check, so caps are enforced mechanically.

## Do not

- Put maintainer-only steps (releases, publishing) or machine-specific paths in shared files.
- Restate a generic ctd convention "for completeness".
- Keep a test inventory by hand; it drifts on renames.
