# Bishal OS website

The official Bishal OS website lives in this `docs/` folder and is
published with **GitHub Pages** from the `main` branch:

- **Live site:** https://mrbishalbaniya.github.io/bishal-os/
- **Pages source:** Settings → Pages → Deploy from a branch → `main` → `/docs`
- **Sync:** every push to `main` redeploys the site automatically.
  The live panels on the homepage also read the public GitHub API in
  the visitor's browser (stars, forks, latest commits, workflow runs),
  and gallery images are served from `assets/wallpapers/` in this repo,
  so repository updates show up on the site without editing HTML.

## Files

| File | Purpose |
|---|---|
| `index.html` | Homepage: hero, features, editions, download, gallery, status, docs, FAQ |
| `styles.css` | Clean modern responsive design, dark + light themes |
| `app.js` | Mobile nav, theme toggle, copy-checksum, live GitHub sync |
| `404.html` | Not-found page |
| `assets/logo.svg` | Bishal OS logo / favicon |
| `.nojekyll` | Serve files as-is, no Jekyll processing |
| `robots.txt`, `sitemap.xml`, `site.webmanifest` | SEO / install metadata |

## Editing

Edit the files above and push to `main`. Keep asset paths relative
(`styles.css`, not `/styles.css`) because a project site is served
under `/bishal-os/`. Keep download sizes, checksums and release-status
claims in sync with `README.md` and
`docs/engineering/RELEASE_STATUS.md` — the site must never claim a
gate has passed before the evidence exists.

## Design

Modern dark landing design in the 21st.dev component style —
spotlight hero, floating pill nav, bento feature grid, marquee,
border-beam desktop mockup, spotlight hover cards, pricing-style
edition cards — implemented in dependency-free HTML/CSS/JS so it
publishes directly from `docs/` with no build step. All icons are
inline SVG (Lucide-style stroke icons); no emoji in the UI.

## Documentation pages

`documentation.html` is the hub (with search); guides live in
`guide/` — getting-started, install, editions, profiles-themes,
tools, building, troubleshooting, release-status. They are generated
by `generate_docs.py` in the website source folder from the
repository's own documents; edit that script and re-run it, then push.
Asset URLs carry a `?v=` cache-bust version — bump it whenever
`styles.css` or `app.js` changes, or phones will serve stale CSS.
