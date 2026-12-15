# What each value asks of the work

The wording people read is on https://connecting-the-dots.dev, and it wins a disagreement. These are its consequences.

## Open, and said plainly

- Reasons are written where the next person looks: the PR, an ADR, the changelog.
- A limit, a failure or a wrong turn is stated first, not found later. "Not yet" comes with what it waits for.
- Prices, budgets and data collection are explained in words a user would use.

*Example:* a release drops a platform. The changelog says so in its first line, with the reason and the last version that supports it.

## Open source

- New work starts from "could this be public?". General-purpose code becomes a library of its own, with no trace of the product it came from.
- Something that stays closed is said to be closed, and why, wherever people would expect the source.
- Openness never covers secrets, personal data or other people's private work.

*Example:* a widget built for a product knows nothing about that product. It is proposed as a package, not buried in the app.

## Our own work, wherever it leads

From [How we work with AI](https://connecting-the-dots.dev/blog/how-we-work-with-ai/):

| | What it is | |
|---|---|---|
| Inspiration | someone's work makes you want to build yours | fine; credit it |
| Competition | the same problem, with your own ideas, design and code | fine |
| Compatibility | reading their file format, implementing a published interface | fine |
| Copying | reproducing the product itself as a substitute, from its docs, screenshots or behaviour | not ours to do |

- If a request amounts to copying, say so and offer the version that is our own answer to the problem.
- Borrowed code keeps its licence and its author's name.
- The test for anything even slightly muddy, using a model included: it has to be the only way to the goal, or the best by a good margin.

*Example:* "make it work like tool X" becomes the question of what people do with X, then our own design for that. "Open X's files" is compatibility: go ahead.

## Easy for everyone

- Interface work is done when it works by keyboard and screen reader, has enough contrast, survives longer translations and right-to-left text, and respects reduced motion.
- Interface text goes through localisation from the first commit, in plain words without idioms.
- The common task needs no manual; the docs explain the rest without assuming expertise.

*Example:* a drag-only interaction is unfinished until there is a keyboard way to do the same.

## People, not audiences

- Contributors, reporters and the projects we build on are named where their work shows: changelog, release notes, notices.
- Answers are written to one person, about what they asked.
- No dark patterns, invented urgency or inflated numbers.

*Example:* the entry for a reported bug thanks the person who found it.

## When they conflict

Values meet each other and the budget: openness against someone's privacy, accessibility against a date. State the conflict, what each choice costs and what you recommend; the maintainer decides, and the decision is written down.
