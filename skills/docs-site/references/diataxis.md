# Diátaxis: the four kinds of page

User-facing documentation follows [Diátaxis](https://diataxis.fr/). It sorts a page by what the reader is doing at the moment they open it, so each page serves one need and gets out of the way of the others.

## The compass

Two questions decide the kind of any piece of text:

- **Doing or knowing?** Steps someone follows with their hands are doing; facts and reasons they carry in their head are knowing.
- **Learning or working?** Someone learning is building competence and follows wherever the page leads; someone working knows what they want and needs the page to get out of the way.

|  | Learning (acquisition) | Working (application) |
|---|---|---|
| **Doing** (action) | Tutorial | How-to guide |
| **Knowing** (cognition) | Explanation | Reference |

Ask the two questions of a sentence, not only of a page: a sentence that answers differently from its page belongs on another page.

## The kinds

### Tutorial: `tutorials/`

A lesson. The reader follows it from nothing to a working result and learns by having done it.

- Show the destination first, then a path that is the only path: no "alternatively", no options, no choices.
- Every step produces something visible, early and often; say what they should see ("The output should look something like…", "Notice that…").
- Give literal text to type; a learner told "write a line" stops to invent one.
- Explanation is the clause that makes the next step make sense; the why is a link, not a paragraph.
- It must work every time, on every supported platform; test it as a user would.
- Voice: "In this tutorial we will…", then "First, do x. Now do y." Never "you will learn…".
- Ends with **Where to go next**.

### How-to guide: `how-to/`

A recipe for a task the reader already wants to do, assuming competence.

- Title it as the goal: "How to export a project", never "Using the export panel". A how-to exists because a user has the task, not because a feature exists.
- Prerequisites, then numbered steps in the order they are done; variations as conditionals ("If you want x, do y").
- Say where every control is the first time it is named.
- No description of what the feature is, no list of every option, no design rationale: each is a clause and a link at most ("Refer to the x reference for every option").
- Judged by whether someone in the middle of their work can follow it without reading anything else first.
- Ends with `## Related`.

### Reference: `reference/`

What a thing is, stated so it can be looked up.

- Austere, neutral, complete; structured like the thing it describes (one entry per command, node, option, code), the same fields in the same order on every entry.
- Tables where entries share fields. Examples illustrate; they do not instruct.
- Describe, don't instruct; no opinion, no story. Warnings only as facts ("Must not be set together with x").
- Generate it from the code's own descriptions where it mirrors code (see `sync.md`).
- One permitted exception: an error or diagnostic entry may carry its remedy in a line or two, because the product links the reader straight there.
- Ends with `## Related`.

### Explanation: `explanation/`

Why things are the way they are: the model behind a feature, the design reasons, the trade-offs, the alternatives, the history where it explains the present.

- Discursive prose that makes connections; the one kind that may hold an opinion ("W is better than z here, because…").
- Title it as the topic ("Projects are folders", "About caching"), never as a task.
- Never a list of options and never steps; a reader who wants to act is sent to the how-to.
- Ends with `## Related`.

### Landing and About

- The landing page orients and routes: four cards, one per kind (learn, do, look up, understand), in the explanation register.
- An About section holds licence, third-party notices and what the product sends. Where it restates a legal document, a rewrite changes structure and voice only, never what a sentence says the document provides.

## Layout

- Top-level groups are the four kinds (plus Start here and About); directories match: `tutorials/`, `how-to/`, `reference/`, `explanation/`. The kind is the directory; frontmatter holds only `title` and `description`.
- Sub-groups are product areas, and a sub-group is a navigation label, never a directory: URLs stay `/how-to/<task>/`, so a page can move between areas without moving.
- A feature is usually four pages of four kinds in four places, joined by links. Grouping by feature again is the layout Diátaxis replaces.
- A planned page is named without a link until it exists; nothing 404s.

## Links between kinds

- How-to, reference and explanation pages end with `## Related`: two to five pages of **other** kinds the reader needs next (the explanation behind a how-to, the reference it consults, the how-to that applies an explanation). Same-kind siblings do not count.
- A tutorial ends with **Where to go next**.
- Links in running text stay sparse; the closing section is where the map is.

## Voice

- Second person ("you") on how-to, reference and explanation; first person plural ("we") only in tutorials.
- No "simply", "just", "easy" or "obviously".
- One term per concept for the whole site, taken from the product's own UI strings; a page never drifts to a synonym mid-way.
- No commentary about the docs site itself.
- British English prose; identifiers and UI labels exactly as the product spells them.

## Mistakes reviewers find most

In order of frequency, from a review of a full restructure:

1. **Another kind's sentences on the page.** A how-to step that describes instead of directing; a how-to that stops to explain a design; an explanation sliding into a list of options. Cut it and link the page of its kind; it is almost always already there.
2. **A fact lost in the move.** The small qualifier that made a sentence true ("on each platform", "per call"). Shortening is not the goal; a fact of this page's kind that its sources carry belongs on it.
3. **Structure.** `## Related` listing same-kind pages; an aside that belongs to no step; a screenshot before the step it shows; a setting named without where it lives.
4. **An invented fact.** A writer's rationale stated as the product's; a UI path assembled from plausible words. If a label is not in the product's strings or code, it is not on the page.
5. **A wrong fact.** A label almost right ("System" where the product says "System (English)"); behaviour inferred rather than sourced; old prose trusted because it reads well. Old prose is a source, not an authority.
6. **Voice and links.** Drift in vocabulary or person; anchors to headings that no longer exist.

## Working with Diátaxis

- Improve iteratively: look at a page, ask how it could be better, make one small change, repeat. Do not start by drawing the whole tree; the structure emerges from pages that are each right.
- When restructuring an existing site, sort sentences (not pages) by the compass first, then write each kind's pages from its pile, and keep every old URL as a redirect.
- Review a page against its own kind's rules above; a reviewer who knows that kind well catches more than a generalist.
