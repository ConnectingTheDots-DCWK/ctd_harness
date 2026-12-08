# ADR, spec, plan, artifact taxonomy

| Kind | Location | Holds | Status |
|---|---|---|---|
| ADR | `docs/adrs/<kebab-sentence>.md` | A decision, context, rejected alternatives, consequences | proposed, accepted, superseded (by link), withdrawn |
| Spec | `docs/specs/<name>.md` | A contract, cited by section number | draft, normative, superseded |
| Plan | `docs/plans/<name>.md` | Context, steps, verification, written before starting | proposed, in progress, done, dropped |
| Artifact | `docs/artifacts/` | A dated measurement, true of one commit | none; dated |
| Internals | `docs/internals/` | Explanation for contributors | none |

Rules:
- ADR names are a sentence of the decision in kebab case, for example `a-callback-is-a-value.md`.
- A status line sits at the top of every ADR and plan; allowed values are linted.
- Supersession is explicit in both directions. A finished plan stays as the record.
- Config and module notes cite an ADR or spec by title or path plus section, never re-explain it. A module that deviates says so and states what remains true.
- Knowingly accepted trade-offs are recorded as an ADR, including what was rejected.
- Planned obsolescence is stated in the component's CLAUDE.md and header comments with a link to the plan.
- CLAUDE.md says how a directory works now; a docs file never summarises it.
- A user or owner scope decision carries the date, who decided, and a repo-qualified issue (`org/repo#123`) only when it limits scope or marks something to delete.
- Measurements say what was measured and on what; unmeasured platforms are said to be unmeasured.
