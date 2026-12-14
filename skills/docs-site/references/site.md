# Docs site: llms.txt, localisation, privacy

## llms.txt

- Generate `llms.txt`, `llms-full.txt` and `llms-small.txt` at build time from the served pages, plus a reference-only set where useful.
- Hand-write only the site description and the details that correct what models commonly get wrong.
- A generated file is never edited by hand; a test or CI step regenerates and compares.

## Localisation

- The default locale sits at the root; other locales under `/<lang>/` with identical slugs.
- Untranslated pages fall back to the default language with a visible notice.
- Every sidebar group and navigation label is translated.
- Build a glossary from the product's own UI strings so terms match.
- Legal, wire-transcribing and generated pages stay in the source language.
- Avoid anchors into translated headings.
- Geo-redirect only on arrival; store no cookie for it unless the privacy notice allows.
- Translated twins change with their source; a drift check lists source pages newer than their twin.

## Privacy and accessibility constraints

- When the privacy page promises no third-party requests, fonts and assets are self-hosted and CI greps for external hosts.
- Replacing a standard control is assessed for lost function, and the loss documented.
- Icon-only links carry a tooltip and a screen-reader-only label.

## Site structure

- Navigation groups are the four Diátaxis kinds plus Start here and About (`diataxis.md`, `starlight.md`).
- Every new content item links out at least once and is reachable from navigation or footer.
- Roadmap pages list versions, not dates; a shipped release shows lines read off its changelog.
