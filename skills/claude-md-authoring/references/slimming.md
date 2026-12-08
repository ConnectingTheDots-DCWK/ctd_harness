# Slimming guide

## Classifying a section

| Class | Signs | Action |
|---|---|---|
| Generic | commit format, branch names, PR flow, test style, language style, release or changelog mechanics, "never commit secrets", toolchain invocation | Delete if the ctd plugin covers it; if not, raise it with the plugin maintainers |
| Domain | product concepts, invariants, formats, boundaries, traps specific to this code | Keep, compressed to rule, why, guard |
| History | "we used to", "wave N", "after the incident", migration stubs, release-state status | Move to ADR, changelog or commit; delete here |
| Perishable | counts, version numbers, "as of" dates, "currently" | Link the authority, generate, or use the verified-on form |
| Duplicate | same text in several files, mutual links | Keep in owner, link from others |
| Enforceable | "always run X before Y", "never push", "use tool Z" | Hook, lint, CI or permission rule; keep a pointer |

## Compression pattern

Before: a paragraph telling how a failure was found, what was tried, and how it was fixed.
After:
- **<Rule as bold sentence.>** <Reason in one line.> Guard: `<test>`. Rationale: <ADR link>.

The story moves to an ADR (context, decision, rejected alternatives, consequences), or a comment at the code seam.

## Checks before finishing

- No generic convention is restated.
- Every rule names a guard or says "manual".
- Every named test, ADR or link target exists.
- No dates, counts or versions except the verified-on form.
- Size is under the cap for the file's level.
- Moved content landed somewhere discoverable (ADR path or changelog entry noted in the report).
