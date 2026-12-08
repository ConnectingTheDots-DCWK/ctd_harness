# Diátaxis page kinds

| Kind | Purpose | Shape | Ends with |
|---|---|---|---|
| Tutorial | Learn by doing a guided, safe task | Numbered steps, one outcome, no choices | "Where to go next" |
| How-to | Achieve a specific goal | Goal title, prerequisites, steps, variations | `## Related` |
| Reference | Look up facts | Neutral, complete, structured the same way every time | `## Related` |
| Explanation | Understand why | Context, concepts, trade-offs, alternatives | `## Related` |

Rules:
- One kind per page. Mixed pages get split; the parts link to each other.
- `## Related` lists 2-5 pages of other kinds, not siblings of the same kind.
- A feature typically yields four linked pages (one per kind), added only where there is content.
- At release, each changelog entry maps to a page of the right kind; a script that lists entries without a page is the check.
- Frontmatter carries `type: tutorial | how-to | reference | explanation`; a lint checks the value and the closing heading.
- Translated twins change together with the source page.
- Headings are stable, since tests and links read them; avoid anchors into translated headings.
