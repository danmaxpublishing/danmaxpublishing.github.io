# danmaxpublishing.github.io

Publisher and support site for **Photo Mode Pro** (DanMaxPublishing), served
by GitHub Pages from this repository's root.

Live: https://danmaxpublishing.github.io/

## Layout

- Hand-written pages: `index.html`, `photo-mode-pro/`, `roadmap/`,
  `support/`, `about/`, `demo/`, `404.html`
- Generated manual: `docs/*/index.html` + `assets/search-index.json`.
  Do not edit these by hand
- Shared assets: `assets/css/site.css`, `assets/js/site.js` (no external
  dependencies, no cookies, no third-party requests)
- WebGL demo build: `demo/Build/` (Unity, committed as-is)

## Regenerating the docs

The manual is ported from the Unity project's MkDocs sources
(`<unity-project>/docs-site/docs`):

```
python tools/build_docs.py [--src <path-to-docs>]
```

Requires Python 3.10+ with `markdown` and `pymdown-extensions` (and `Pillow` for
the picture sizes). Pictures for the manual go to `<unity-project>/docs-site/docs/img`;
the script copies them to `assets/img/docs` and prints the ones a page names that
are not there yet. A new page needs an entry in the script's `NAV` list and in
`sitemap.xml`. The output
is committed; the site itself has no build step.

## Deploying

Push to `main`. GitHub Pages publishes the repository root.
