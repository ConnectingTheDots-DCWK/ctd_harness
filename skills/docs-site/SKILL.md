---
name: docs-site
description: Write and structure docs: Diátaxis pages, Astro + Starlight sites, deployment (Vercel or GitHub Pages), README, generated reference, llms.txt, ADRs. Use when adding docs or building a docs site.
---

# Documentation sites and docs structure

Detail lives in `references/`: `diataxis.md`, `starlight.md`, `deploy.md`, `readme.md`, `sync.md`, `decisions.md`, `site.md`. Prose is British English; identifiers and UI labels are spelled as the product spells them. Facts that change are not written by hand.

## Choosing where something goes

1. Maintainer or agent knowledge about how code works: the directory's CLAUDE.md (see the claude-md-authoring skill), not the docs site.
2. Consumer explanation of the idea: README, short, linking onward.
3. A decision and why alternatives lost: an ADR. A contract: a spec. Work in flight: a plan.
4. User-facing documentation: a docs-site page of exactly one Diátaxis kind.
5. A measurement: a dated artifact, true of one commit.

## Page kinds (Diátaxis)

Every user-facing page is one of four kinds, chosen by two questions: is the reader doing or knowing, learning or working?

|  | Learning | Working |
|---|---|---|
| **Doing** | Tutorial: a lesson with one path and visible results | How-to: "How to <goal>", steps, assumes competence |
| **Knowing** | Explanation: why, trade-offs, alternatives | Reference: austere, complete, uniform entries |

The kind is the directory (`tutorials/`, `how-to/`, `reference/`, `explanation/`); a sentence of another kind is cut and linked. How-to, reference and explanation end with `## Related` (2-5 pages of other kinds); a tutorial ends with "Where to go next". A feature is typically four linked pages. Per-kind rules, voice, layout and the mistakes reviewers find most: `references/diataxis.md`.

## Building the site

Docs sites are Astro + Starlight, static output: the four kinds are the sidebar groups, product areas are sub-group labels (never directories), every page is named by slug, and a moved page keeps its old URL as a redirect. `tool/check.sh` builds the site with the links validator on every PR. Scaffold, config, components, overrides, localisation, plugins and checks: `references/starlight.md`.

## Deploying

The documented software decides the host: a product (commercial software) deploys to Vercel, by hand with `vercel --prod` and git deploys off; open source deploys to GitHub Pages through a workflow, including open-source pieces of a product. A deploy is a release step and runs only when asked. Details and the workflow: `references/deploy.md`.

## Keeping docs true

1. Facts are lifted from the source of truth (README, changelog, specs, UI strings, tool descriptions, help strings); where page and product disagree, the page is wrong.
2. Reference mirrored from code is generated from the definitions' own description fields by one script; a test refuses missing descriptions; CI regenerates and fails on a diff.
3. Every doc URL the product emits is one entry in a single link table; a test resolves each entry against the docs source and skips itself when that source is absent.
4. A test ties exposed surface to documentation, so adding a tool or command without a page fails the suite.
5. No claim the product cannot back; state scope feature by feature.

Details: `references/sync.md`.

## Other topics

- README skeleton for public repos, public doc set, licence pointer: `references/readme.md`.
- ADR, spec, plan taxonomy and status: `references/decisions.md`.
- llms.txt, localisation, privacy constraints, site structure: `references/site.md`.

## Checklist when adding a feature page

1. Pick the kind with the compass; write only that kind, in its directory.
2. Lift facts from source; link, do not paste. Every UI label is read off the product's strings.
3. Name the page in the sidebar under its area; add a redirect if it replaces an old URL.
4. Add the `## Related` or "Where to go next" section; update the pages that should link back.
5. Add the link-table entry and run the link test, if the product links the page.
6. Update translated twins together with the source page, or mark them pending.
7. Run `tool/check.sh` (the build catches frontmatter, MDX and link errors).
8. Add or update the curated changelog entry; the README changes only if an area paragraph changes.
