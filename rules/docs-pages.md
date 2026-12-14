# Docs-site page conventions

Conventions for user-facing documentation pages (a docs site's `src/content/docs/`). Full guidance, site build and deployment: the ctd:docs-site skill.

## One Diátaxis kind per page

- **The kind is the directory:** `tutorials/` (learning by doing), `how-to/` (doing a task while working), `reference/` (looking facts up), `explanation/` (understanding why). Pick it by asking of the text: doing or knowing? learning or working?
- **Tutorial:** one guaranteed path from nothing to a visible result; literal text to type; no options or alternatives; the why is a link. "In this tutorial we will…", never "you will learn…". Ends with "Where to go next".
- **How-to:** titled "How to <goal>", a task a user has rather than a feature tour; prerequisites, then numbered steps; says where each control is; no description of what a feature is and no design rationale. Ends with `## Related`.
- **Reference:** austere, neutral, complete; structured like the thing described, the same fields in the same order on every entry; tables for shared fields; describes, never instructs. Generated from code where it mirrors code. Ends with `## Related`.
- **Explanation:** discursive prose on why, the model, trade-offs and alternatives; may hold an opinion; never steps or a list of options. Ends with `## Related`.
- **A sentence of another kind is cut and linked** to the page of its kind, which usually already exists.
- **`## Related` lists 2-5 pages of other kinds,** never same-kind siblings; running-text links stay sparse.

## Facts and voice

- **Every fact is lifted from the product's own sources** (UI strings, changelog, specs, help text, code); a UI label not found there is not on the page. When page and product disagree, the page is wrong. Old prose is a source, not an authority.
- **Shortening never drops the qualifier that made a sentence true.**
- **"You" on how-to, reference and explanation; "we" only in tutorials.** No "simply", "just", "easy". One term per concept, the product's own.
- **British English prose; identifiers and labels spelled as the product spells them.**

## Starlight mechanics

- **Frontmatter is `title` and `description`;** quote a value containing `: `.
- **`.mdx` only when the page imports a component** (`Steps`, `Tabs`, `Aside`, `Card`, `LinkCard` from `@astrojs/starlight/components`); a component in `.md` renders as text. Escape braces in MDX prose (`\{count\}`).
- **A new page is named in the sidebar by slug,** under its area label, or it is invisible in the menu.
- **A moved or renamed page leaves a redirect that is never removed;** headings the product or a test links to keep their spelling.
- **Translated twins change with their source page,** same slug under `<lang>/`.
- **The build is the test:** run the repo's `tool/check.sh` before reporting a page done.
