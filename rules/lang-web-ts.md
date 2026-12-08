Conventions for TypeScript, JavaScript, CSS, Astro and MDX files and their package and compiler config.

## Toolchain
- **pnpm is the package manager; `packageManager` and `engines.node` are declared in package.json.** CI reads both (`node-version-file`, pnpm setup from the same file) so versions have one home.
- **Installs in CI use `pnpm install --frozen-lockfile`.** A drifting lockfile then fails the build instead of shipping unreviewed versions.
- **Native build scripts are approved explicitly in `pnpm-workspace.yaml` (`allowBuilds`), one comment per entry.** Unlisted install scripts do not run.
- **A tool that refuses a new TypeScript major is held back with a Dependabot `ignore` for `version-update:semver-major`.** The entry carries a comment naming the condition for lifting it.
- **Repo scripts run by plain Node use `.mjs` with `node:` built-ins only.** Constants that framework config must import also live in plain `.mjs`.
- **One aggregate `pnpm check` (lint, typecheck, tests, build) is the definition of done.** Hooks and CI call the same pieces.

## Types and lint
- **`strict` is on and `tsc --noEmit` (or the framework's check, such as `astro check`) runs in CI.** Closed sets are literal-union types, not `string`.
- **Every repo has a typecheck and one linter.** Biome's recommended preset is the default; turning off a rule carries a comment.
- **Sibling apps in a multi-app checkout are listed once in tsconfig `exclude` and the linter's ignores.** Neither tool stops at directory boundaries.
- **Vendored or scaffolded UI is committed unmodified first, then excluded from lint and format.** The diff then shows what is ours.
- **Modules that hold tokens or call privileged APIs import `server-only` (or the framework equivalent).** A client import then fails the build.
- **Foreign-call boundaries (WASM, FFI, workers) go through one choke point that maps failures to typed errors.** Errors are identified by a property, not class or name, which minifiers rename.

## Formatting
- **Biome formats and lints every file it can parse; Prettier handles only `.astro` and `.mdx`.** One formatter per file type, never both on the same file.
- **Shared settings: line width 100, 2-space indent, single quotes, semicolons.** Both tools read the same values; a repo override is stated in config with a reason.
- **Hooks and CI run check-only (`biome check`, `prettier --check --ignore-unknown`); nothing rewrites files in a hook.** A rewriting hook turns one failed commit into two; `pnpm format` is manual.
- **Prose and Markdown, generated output, lockfiles and build directories are excluded from formatting.** Hand-padded tables and generated files stay as written.
- **Reformat-only commits are listed in `.git-blame-ignore-revs`.** Blame then keeps pointing at the real change.

## Design tokens and theming
- **Colours live in one token file and are used by semantic role, never as raw accent values.** Decorative tokens are marked as such.
- **Brand values are copied verbatim from the source of truth.** Intermediate shades come from `color-mix` between anchors, not invented ramp colours.
- **Text colours are contrast-checked (WCAG AA: 4.5:1 text, 3:1 boundaries) in every theme, by a script, not by eye.**
- **One colour has one meaning.** Reusing a status colour for decoration weakens both uses.
- **Theming keys off a single `data-theme` attribute on the root.** Dark tokens are redefined under it; `prefers-color-scheme` only sets its initial value; no parallel `.dark` selector.
- **Token blocks shared across sites come from a sync script or package with a CI diff check.** Hand copies drift.

## CSS craft
- **Cascade layers beat `!important`.** The override layer is declared after the framework's, with order set once in the entry stylesheet.
- **Hover effects sit under `@media (hover: hover)`; touch gets an `:active` state.** Sticky hover on touch screens looks broken.
- **Animation is wrapped in a reduced-motion check (`prefers-reduced-motion`, or `gsap.matchMedia()` with a motion-OK condition).** Utility `motion-reduce:` fallbacks cover CSS-only motion.
- **A grid or flex item holding a wide child needs `min-width: 0`.** Single-column mobile grids declare their one column explicitly.
- **Gradient borders use `background-origin: border-box`.** Rings are a real border plus padding, not stacked `box-shadow` spreads.
- **Tailwind custom utilities are declared with `@utility`, and custom class names are checked against vendor utilities for clashes.** Show/hide classes go on a wrapper, not through a class-merging helper.
- **Webview edge surfaces use `env(safe-area-inset-*)` with `viewport-fit=cover`.** `backdrop-filter` is avoided where Android WebView ignores it.

## SSR and hydration
- **Values that exist only on the client (time, `localStorage`, persisted stores, viewport) render a neutral server value first, then the client value.** Rendering them directly causes hydration mismatches.
- **Per-page data (such as locale) reaches islands as props; module-level store state is not read during render.** Server renders then stay request-independent.
- **React uses `useSyncExternalStore` with a `getServerSnapshot` returning the neutral value and cached, `Object.is`-stable snapshots.** Freshness is computed on the client, not at prerender.

## Framework pointers
- **Framework specifics (Next.js, Astro/Starlight) live in the repo's own docs or a framework skill.** Generated pages are never hand-edited and carry a header marker; CI regenerates and diffs.
- **Browser-facing libraries are tested in Chromium, Firefox and WebKit before release.** Real Safari remains unproven unless tested by hand.
