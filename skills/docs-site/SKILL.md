---
name: docs-site
description: Structure docs sites and repo docs: Diátaxis, README, generated reference, llms.txt, ADR/spec/plan, localisation. Use when adding or reorganising documentation.
---

# Documentation sites and docs structure

Detail lives in `references/`: `diataxis.md`, `readme.md`, `sync.md`, `decisions.md`, `site.md`. Prose is British English; identifiers are spelled as the code spells them. Facts that change are not written by hand.

## Choosing where something goes

1. Maintainer or agent knowledge about how code works: the directory's CLAUDE.md (see the claude-md-authoring skill), not the docs site.
2. Consumer explanation of the idea: README, short, linking onward.
3. A decision and why alternatives lost: an ADR. A contract: a spec. Work in flight: a plan.
4. User-facing documentation: a docs-site page of exactly one Diátaxis kind.
5. A measurement: a dated artifact, true of one commit.

## Page kinds (Diátaxis)

Every page is one of tutorial, how-to, reference, explanation. A page stays in its kind and links to the others. How-to, explanation and reference end with `## Related` (2-5 pages of other kinds); a tutorial ends with "Where to go next". A feature is typically four linked pages. Check frontmatter `type` and the closing heading with a script. See `references/diataxis.md`.

## Keeping docs true

1. Facts are lifted from the source of truth (README, changelog, specs, tool descriptions, help strings); where page and product disagree, the page is wrong.
2. Reference mirrored from code is generated from the definitions' own description fields by one script; a test refuses missing descriptions; CI regenerates and fails on a diff.
3. Every doc URL the product emits is one entry in a single link table; a test resolves each entry against the docs source and skips itself when that source is absent.
4. A test ties exposed surface to documentation, so adding a tool or command without a page fails the suite.
5. No claim the product cannot back; state scope feature by feature.

Details: `references/sync.md`.

## Other topics

- README skeleton for public repos, public doc set, licence pointer: `references/readme.md`.
- ADR, spec, plan taxonomy and status: `references/decisions.md`.
- llms.txt, localisation, privacy constraints, site checks: `references/site.md`.

## Checklist when adding a feature page

1. Pick the kind; write only that kind.
2. Lift facts from source; link, do not paste.
3. Add the link-table entry and run the link test.
4. Add the `## Related` or "Where to go next" section.
5. Update translated twins together with the source page, or mark them pending.
6. Add or update the curated changelog entry; the README changes only if an area paragraph changes.
