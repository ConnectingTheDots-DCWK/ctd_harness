# Deploying a docs site

## Where it goes

| The documented software is | Host | Domain |
|---|---|---|
| A product (commercial software) | Vercel | the product's own, e.g. `docs.<product>.<tld>` |
| Open source | GitHub Pages | `<org>.github.io/<repo>/`, or a custom domain |

The question is what the docs describe, not where the docs repo lives: a product's public docs repo still deploys to Vercel. An open-source library, binding or tool that belongs to a product (an SDK, an integration, a file-format reader) deploys to GitHub Pages from its own repo, and the product's site links to it.

Either way the site is static Astro output; no server adapter.

## Vercel (products)

- One Vercel project per site, its Root Directory pointing at the docs repo (or the directory holding the site).
- **Nothing deploys on a push.** `vercel.json` in the project's Root Directory carries:

  ```json
  {
    "$schema": "https://openapi.vercel.sh/vercel.json",
    "git": { "deploymentEnabled": false }
  }
  ```

  so no branch or pull request makes a preview or production build. A deploy is `vercel --prod` from a clean checkout linked to the project (`vercel link`), after `tool/check.sh` passes. It is a release step: run it only when asked.
- `vercel --prod` uploads the files on disk. A site that is a submodule of another checkout must be initialised first (`git submodule update --init <path>`), or an empty directory deploys an empty site.
- Redirects that depend on request headers (an arrival redirect by country or language) live in `vercel.json`; page moves live in Astro's `redirects` so they also work on a local preview.
- The custom domain is set in the Vercel project; `site` in `astro.config.mjs` matches it.

## GitHub Pages (open source)

Once per repo, a repository setting (only when asked): Settings → Pages → Source → **GitHub Actions**. Without it the deploy job fails with a 404.

`site` and `base` in `astro.config.mjs` must match the URL: a project site is `site: 'https://<org>.github.io'`, `base: '/<repo>/'`; a custom domain needs no `base`. Astro does not rewrite links written in pages: with a `base`, every internal link and `public/` asset path carries it (`/<repo>/how-to/install/`), and components build URLs from `import.meta.env.BASE_URL`. Sidebar slugs and redirects in config need no prefix. `starlight-links-validator` reports a link missing the base.

`.github/workflows/docs.yml`:

```yaml
# Publishes the docs site to GitHub Pages on every push to main. Pull requests
# are already built by the check workflow (tool/check.sh), so this one only
# deploys. Pages → Source must be "GitHub Actions".
name: docs

on:
  push:
    branches: [main]
    paths: [docs/**, .github/workflows/docs.yml]   # drop in a docs-only repo
  workflow_dispatch:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-24.04
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      - uses: withastro/action@a8b97df764791eb61fbf3338ef713b0e61ae05c5 # v6.1.4
        with:
          path: ./docs          # the directory holding package.json; "." for a docs-only repo
          # node-version and package-manager are read from package.json when omitted

  deploy:
    needs: build
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    # One deploy at a time, and never cancelled halfway.
    concurrency:
      group: pages
      cancel-in-progress: false
    permissions:
      pages: write      # the deployment
      id-token: write   # the OIDC token Pages accepts
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - id: deployment
        uses: actions/deploy-pages@v5
```

- `withastro/action` installs, builds and uploads the Pages artifact; it is third-party, so pinned by SHA (`ctd:supply-chain`). Refresh the SHA from the action's latest release when adopting this.
- Only the deploy job holds `pages: write` and `id-token: write`.
- The `pages` concurrency group sits on the deploy job, not the workflow: a workflow-level group shared with pull-request builds would let them cancel each other.
- A site in a repo that also publishes another Pages artifact (a web demo) shares one Pages site: build both into one artifact, or give the docs a custom domain on a separate repo.
