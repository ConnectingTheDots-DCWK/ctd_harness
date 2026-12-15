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

Two duties for whoever does the work, the maintainer, Claude or a contributor: credit those who contribute, and be straight with those who rely on the result.

**Credit**

- A contribution is credited where it ships: the changelog entry or release notes name its author, and a squash keeps the `Co-authored-by` lines.
- A contribution reworked or finished by us is still its author's: build on their commits, or credit them as co-author.
- Projects we build on are named in the notices and, where they shaped the design, in the docs.

**Talking to the consumer,** who is a product's user or a developer relying on a library. "Open, and said plainly" and "Open source" apply to both:

- Say what changes for them, in their terms: what they see and do for a user, the API and the migration for a developer. Internal names and refactors stay out.
- A breaking change, a dropped platform, a known limit or a mistake of ours is stated up front, with what to do about it.
- Say what is closed, what is not planned and what is undecided. Never promise a date or a feature the maintainer has not settled.
- No dark patterns, invented urgency or inflated numbers.

*Example:* a library renames a method its users call. The changelog entry gives the old and new names and the one-line migration, and credits the contributor who wrote the change. The release notes of a product using that library mention it only if its users would notice.

## When they conflict

Values meet each other and the budget: openness against someone's privacy, accessibility against a date. State the conflict, what each choice costs and what you recommend; the maintainer decides, and the decision is written down.
