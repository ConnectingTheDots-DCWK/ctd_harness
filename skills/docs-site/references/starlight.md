# Building a docs site with Astro and Starlight

User-facing docs sites are [Astro](https://astro.build/) with [Starlight](https://starlight.astro.build/), static output, pnpm, TypeScript. Starlight is pre-1.0 and moves fast: read its changelog at every upgrade, pin through the lockfile, and keep overrides few so upgrades stay cheap.

## Where the site lives

- **Product with a separate docs repo:** a public repo of its own, so anyone can propose a change through Starlight's *Edit page* link, even when the product's source is private. The edit link and the GitHub icon point at public repos only; a link into a private repo is a 404 for the reader.
- **Open-source project:** a `docs/` directory in the project's repo, with its own `package.json` and a `pnpm-workspace.yaml` beside it so pnpm does not walk up into a parent workspace.
- **Licences for a public docs repo of a commercial product:** prose and images CC BY 4.0 (`LICENSE-docs`), site code MIT (`LICENSE`); neither covers the product's name or mark. An open-source project's docs take the project's licence.

## Scaffold

```sh
pnpm create astro@latest -- --template starlight            # or starlight/tailwind
pnpm add -D @astrojs/check typescript prettier prettier-plugin-astro
pnpm add starlight-links-validator starlight-llms-txt
```

Then the harness baseline (`ctd:repo-bootstrap`): `mise.toml` pinning Biome, `packageManager` and `engines.node` in `package.json`, `biome.jsonc`, Prettier for `.astro` and `.mdx` only, `tool/check.sh` (below).

```
astro.config.mjs            the integration, sidebar, redirects, plugins
src/content.config.ts       docs (docsLoader/docsSchema), i18n when localised
src/content/docs/           index.mdx, tutorials/, how-to/, reference/, explanation/, about/
src/content/docs/<lang>/    translated twins, same slugs
src/content/i18n/<lang>.json   Starlight UI strings per language
src/styles/                 customCss entry and tokens
src/components/             overrides and content components
public/                     favicon and files served as-is
```

```ts
// src/content.config.ts
import { defineCollection } from 'astro:content';
import { docsLoader, i18nLoader } from '@astrojs/starlight/loaders';
import { docsSchema, i18nSchema } from '@astrojs/starlight/schema';

export const collections = {
  docs: defineCollection({ loader: docsLoader(), schema: docsSchema() }),
  i18n: defineCollection({ loader: i18nLoader(), schema: i18nSchema() }),
};
```

## astro.config.mjs

```js
// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import starlightLinksValidator from 'starlight-links-validator';
import starlightLlmsTxt from 'starlight-llms-txt';

export default defineConfig({
  site: 'https://docs.example.com',   // GitHub Pages: 'https://<org>.github.io' plus base below
  // base: '/<repo>/',                // GitHub Pages project site only
  redirects: {
    // '/old/slug/': '/how-to/new-slug/',   never removed once published
  },
  integrations: [
    starlight({
      title: '<Product>',
      description: '<One sentence, reused by search engines and llms.txt.>',
      editLink: { baseUrl: 'https://github.com/<org>/<public-repo>/edit/main/' },
      social: [{ icon: 'github', label: 'GitHub', href: 'https://github.com/<org>/<public-repo>' }],
      customCss: ['./src/styles/index.css'],
      defaultLocale: 'root',
      locales: { root: { label: 'English', lang: 'en' } },
      plugins: [starlightLinksValidator(), starlightLlmsTxt({ projectName: '<Product>' })],
      sidebar: [
        { label: 'Start here', items: ['start-here/what-it-is'] },
        { label: 'Tutorials', items: ['tutorials/first-project'] },
        { label: 'How-to guides', items: [
          { label: '<Area>', collapsed: false, items: ['how-to/install', 'how-to/export-a-project'] },
        ] },
        { label: 'Reference', items: ['reference/cli', 'reference/settings'] },
        { label: 'Explanation', items: ['explanation/projects-are-folders'] },
        { label: 'About', items: ['about/licence'] },
      ],
    }),
  ],
});
```

## Sidebar and URLs

- **Groups are the four Diátaxis kinds; sub-groups are product areas and only labels.** Every page is named by slug in the sidebar, under its sub-group, so a page moves between areas without its URL changing.
- **A page not named in the sidebar is invisible in the menu**, reachable only by path and search. `autogenerate: { directory }` is acceptable for a large uniform reference directory; elsewhere name pages explicitly, because the order is a decision.
- **A page that moves keeps its old URL in `redirects`, for ever**, when anything outside the site (an installed app, another repo, a search result) may link it. A redirect drops the `#fragment`, so an old anchor lands at the top of the new page.
- Headings that the product or a test links to (one per command, tool, error code) are stable and spelled exactly; they are an interface.

## Pages

- `.md` for prose; `.mdx` only when the page imports a component. A component or MDX comment in a `.md` file renders as literal text.
- Frontmatter is `title` and `description`. Quote either when it contains `: `, or the YAML error fails the whole build.
- A brace in MDX prose is a JavaScript expression: escape it (`\{count\}`) or reword.
- Components from `@astrojs/starlight/components`: `Steps` (how-to and tutorial steps), `Tabs`/`TabItem` with `syncKey` (per-platform or per-language variants), `Aside` (note, tip, caution, danger), `Card`/`CardGrid`/`LinkCard` (landing page routing). Markdown asides (`:::note`) need no import.
- `template: splash` with `hero` only on the landing page.
- `draft: true` keeps a page out of production; a draft cannot be named in the sidebar.

## Customising

- **Config and CSS first; component overrides last.** An override is a Starlight component frozen at the version it was copied from and re-read at every upgrade; it earns its place only when no stylesheet or config key can reach the change. Keep the list in `components` short and say why for each.
- Starlight's styles sit in the `starlight` cascade layer. Declare the order once in the `customCss` entry (for Tailwind 4: `@layer base, starlight, theme, components, utilities;`) and keep site tokens in one file.
- Code blocks are Expressive Code, themed through `expressiveCode.styleOverrides` in config rather than CSS. A custom language grammar goes in `expressiveCode.shiki.langs`.
- When the privacy notice promises no third-party requests, self-host fonts (`@fontsource`) and add no external scripts.
- After changing `expressiveCode` or styles, clear `dist`, `.astro` and `node_modules/.vite` before believing a broken render: a stale hashed stylesheet looks like a config error.

## Localisation

- `defaultLocale: 'root'` keeps the default language at `/` with no prefix; each other locale is an entry in `locales` and a directory under `src/content/docs/<lang>/` with identical slugs.
- Untranslated pages fall back to the default language, so a locale can be filled in gradually.
- Sidebar labels carry `translations`; Starlight UI strings live in `src/content/i18n/<lang>.json`.
- The rest (glossary, drift checks, what stays untranslated): `site.md`.

## Plugins worth having

| Plugin | Why |
|---|---|
| `starlight-links-validator` | Fails the build on a broken internal link or anchor in Markdown and MDX |
| `starlight-llms-txt` | Generates `llms.txt`, `llms-full.txt`, `llms-small.txt` and custom sets from the served pages; write only `description` and `details` |
| `starlight-versions` | Versioned docs; naming a version snapshots `src/content/docs/` into the source tree, so add the first slug only when the first documented release is superseded |

Add a plugin for a need the site has, not because it exists; each is an upgrade to track.

## Checks

`tool/check.sh` is the one definition of green, run by the hooks and by CI on every pull request:

```sh
pnpm install --frozen-lockfile
biome ci --error-on-warnings .
pnpm exec prettier --check '**/*.{astro,mdx}'
pnpm exec astro check
pnpm build                     # the site's test: frontmatter, MDX, links, components
```

Add, as scripts rather than prose: a Diátaxis lint (kind directory against the closing heading), a sidebar check that every page is named, and a translation drift check. Checks against the deployed origin run on a schedule or on `main`, never as a PR check.

## Deploying

Vercel or GitHub Pages depending on what the docs describe: `deploy.md`.
