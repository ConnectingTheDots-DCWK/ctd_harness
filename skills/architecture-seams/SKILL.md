---
name: architecture-seams
description: Use when adding or splitting packages or modules, wrapping a third-party dependency, writing bindings over a C ABI, or choosing between hand-rolling and adopting a library.
---

# Architecture seams

A boundary that exists only in prose will be crossed. Every rule below ends in something a tool checks.

## 1. Layers and dependency direction

1. **Dependencies point one way:** UI and app depend on domain, domain on core, core on nothing of ours above it. Draw the allowed edges before writing code.
2. **Reusable packages know nothing of the product or the host framework:** no domain nouns, no UI, state or storage dependencies, no imports from the host. The host passes behaviour in through parameters, callbacks or an interface.
3. **A pure core owns no clock, filesystem, thread or entropy.** The host injects time and applies returned commands. Platform code sits behind a feature gate or one adapter. Libraries never print or exit.
4. **Optional capabilities are caller-supplied** (absent means off), not detected at runtime.
5. **Business rules are implemented and tested once, in the core.** Bindings and adapters carry values and add spelling, not behaviour.
6. **Extract a package when a second consumer is coming,** as a copy-move with its own manifest, README, changelog, licence and tests.

## 2. Enforce with a config-driven import checker

1. **Forbidden imports live in a rules file, not in prose.** The checker reads it; adding a boundary is a config edit. Use an existing tool where one fits (for example a lint rule that restricts imports); otherwise ship one small script.
2. **Each rule has a name, scope globs, forbidden import patterns and a reason.** Failing output names the rule, `file:line` and the fix.
3. **Match the dependency, not a substring.** Resolve imports to package names; a grep for "flutter" in a name gives false positives.
4. **Run it twice:** as a pre-commit/pre-push hook on changed files and in the aggregate check in CI on the whole tree.
5. **Cover the standard rules:** no reach into another package's internals; pure packages import no UI, I/O or platform libraries; only the seam file imports a wrapped dependency; no host imports in reusable packages.
6. **Allowlists name whole files, never patterns,** and each addition is a review decision.

Rules-file shape and a minimal checker: `references/import-checker.md`.

## 3. Wrap third-party dependencies

1. **One seam file wraps each swappable or third-party implementation** (compiler, audio, renderer, storage, native binding). Exactly one library file and one test file import it; the import checker enforces that.
2. **Plain data crosses the seam:** request and result types of ours, no third-party types in signatures.
3. **Provide a second implementation** (in-memory, silent, inline) for tests. It implements the same interface; it is not a mock.
4. **Keep heavy optional dependencies out of the main entry point,** in a secondary library or entry, so tests and light consumers do not load them.
5. **Prove behaviour you rely on.** Do not trust a library's defaults: pin them with a canary test, read the source rather than the README.
6. **Pin volatile dependencies exactly;** the manifest is the authority, docs do not repeat version numbers.

## 4. Bindings over a C ABI

1. **The core owns the behaviour; the binding only marshals.** Constants duplicated across sides are pinned by a test on each side, or generated from one source.
2. **One long-lived worker (thread, isolate) creates, drives and frees each native handle.** Callers hold no pointers.
3. **Do not rely on thread-local error state across the boundary** (such as a last-error call); return errors in the result.
4. **Do not free buffers an asynchronous operation may still use.**
5. **Parity across languages runs through shared fixtures:** one data file read by every implementation, with the spec as the text and the fixtures as the proof.
6. **Test the binding with a canary** that loads the real library and calls the smallest function.

## 5. One public file per package

1. **Each package exposes one barrel (public) file with explicit exports.** Internals are not imported from outside.
2. **Adding an export is safe; removing one is a breaking change.**
3. **Other code imports through the barrel or boundary module** (one for localisation, one for platform, one for SEO metadata), never around it.
4. **Re-export on move:** a moved file leaves a one-line re-export so callers keep working until they are updated.

## 6. Hand-roll or adopt

| Situation | Choice |
|---|---|
| Cryptography, authentication, signature verification | Always a vetted library |
| Parsers of untrusted or security-sensitive input (XML, archives, URLs, markup) | Always a vetted library |
| More than about a page of code to replace | Adopt a maintained library |
| A few lines, no edge cases of its own | Hand-roll, with a comment saying why |
| Abandoned or unmaintained wrapper | Upstream plus a thin shim of ours |

Before adopting: check the licence, last release, open issues, and whether it pulls a large transitive tree. Isolate it behind a seam (section 3). Record the choice where the next reader will look.

## Checklist

- [ ] Allowed dependency edges written down and in the checker's rules file
- [ ] Checker runs in the hook and in the aggregate check
- [ ] Each third-party dependency has one seam file and a test double
- [ ] One public file per package
- [ ] Crypto and security-sensitive parsing use vetted libraries
