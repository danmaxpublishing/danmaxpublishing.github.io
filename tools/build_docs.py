#!/usr/bin/env python3
"""One-time porter: converts the Photo Mode Pro MkDocs manual into the site's
own static HTML design. Re-run whenever the source docs change:

    python tools/build_docs.py [--src <unity-project>/docs-site/docs]

Outputs docs/<slug>/index.html plus assets/search-index.json.

Pictures: a line of its own like
    ![alt text](../img/name.webp "Caption")
in a page becomes a captioned figure that opens in the image viewer. The file
is taken from <src>/img and copied to assets/img/docs. While the file does not
exist yet the figure is left out and the build prints a warning, so a page can
name its picture before the picture is made.
No build step is needed to serve the site; the generated HTML is committed.

Trust note: the source markdown is owner-authored and treated as trusted;
raw HTML in it passes through unsanitized (the site CSP is the backstop).
"""

import argparse
import html as html_mod
import json
import re
import shutil
import sys
from pathlib import Path

import markdown

REPO = Path(__file__).resolve().parent.parent
# The docs repo lives at <unity-project>/SupportSite/photo-mode-pro-docs and
# the manual sources at <unity-project>/docs-site/docs.
DEFAULT_SRC = REPO.parent.parent / "docs-site" / "docs"

SITE_NAME = "DanMaxPublishing"
PRODUCT = "Photo Mode Pro"

# (source file, slug ('' = docs home), sidebar title, group)
NAV = [
    ("index.md", "", "Overview", "Getting started"),
    ("quick-start.md", "quick-start", "Quick Start", "Getting started"),
    ("core-concepts.md", "core-concepts", "Core Concepts", "Getting started"),
    ("how-to/feature-layout.md", "feature-layout", "Feature Layout & Advanced Controls", "Set it up"),
    ("how-to/settings.md", "settings", "Settings Inspector", "Set it up"),
    ("how-to/controls.md", "controls", "Controls & Hotkeys", "Set it up"),
    ("how-to/theming.md", "theming", "Theming the UI", "Set it up"),
    ("editor-tools.md", "editor-tools", "Editor Tools", "Set it up"),
    ("how-to/camera.md", "camera", "Camera", "Photo mode tabs"),
    ("how-to/framing-aids.md", "framing-aids", "Framing Aids", "Photo mode tabs"),
    ("how-to/physical-camera.md", "physical-camera", "Pro Camera", "Photo mode tabs"),
    ("how-to/scrubbing.md", "scrubbing", "Animation Frame", "Photo mode tabs"),
    ("how-to/relighting.md", "relighting", "Runtime Relighting", "Photo mode tabs"),
    ("how-to/rig-presets.md", "rig-presets", "Light Rig Presets", "Photo mode tabs"),
    ("how-to/effects.md", "effects", "Effects & Depth of Field", "Photo mode tabs"),
    ("how-to/presets.md", "presets", "Presets", "Photo mode tabs"),
    ("how-to/luts-and-looks.md", "luts-and-looks", "Filters & Looks", "Photo mode tabs"),
    ("how-to/stickers-and-frames.md", "stickers-and-frames", "Stickers & Frames", "Photo mode tabs"),
    ("how-to/capture.md", "capture", "Capture", "Photo mode tabs"),
    ("how-to/tiled-capture.md", "tiled-capture", "Large Sizes (Tiled Capture)", "Photo mode tabs"),
    ("how-to/render-layers.md", "render-layers", "Render Layers (AOV)", "Photo mode tabs"),
    ("how-to/gallery.md", "gallery", "Gallery", "Photo mode tabs"),
    ("how-to/capture-studio.md", "capture-studio", "Capture Studio & Shot Lists", "Beyond the panel"),
    ("how-to/events-and-api.md", "events-and-api", "Events & Scripting", "Beyond the panel"),
    ("integrations.md", "integrations", "Integrations", "Beyond the panel"),
    ("how-to/webgl-mobile-2d.md", "webgl-mobile-2d", "WebGL, Mobile & 2D", "Beyond the panel"),
    ("pipelines.md", "pipelines", "Per-Pipeline Notes", "Reference"),
    ("support-matrix.md", "support-matrix", "Platform & Pipeline Support", "Reference"),
    ("performance.md", "performance", "Performance", "Reference"),
    ("faq.md", "faq", "FAQ", "Help"),
    ("troubleshooting.md", "troubleshooting", "Troubleshooting", "Help"),
    ("changelog.md", "changelog", "Changelog", "Help"),
    ("upgrade-guide.md", "upgrade-guide", "Upgrade Guide", "Help"),
    ("blog/index.md", "blog", "Blog", "Help"),
]

# Map source .md paths (as referenced in links) to slugs.
MD_TO_SLUG = {}
for src, slug, _, _ in NAV:
    MD_TO_SLUG[src] = slug
    # Bare-name links from how-to/ pages; first NAV entry wins so
    # blog/index.md cannot claim the docs home's bare "index.md".
    MD_TO_SLUG.setdefault(src.split("/")[-1], slug)

MD_EXTENSIONS = [
    "tables",
    "attr_list",
    "admonition",
    "toc",
    "pymdownx.highlight",
    "pymdownx.superfences",
    "pymdownx.details",
]

MD_CONFIG = {
    "toc": {"permalink": "¶", "toc_depth": "2-3"},
    "pymdownx.highlight": {"css_class": "codehilite", "guess_lang": False},
}


def nav_html(active_slug: str, root: str) -> str:
    groups: dict[str, list] = {}
    for _, slug, title, group in NAV:
        groups.setdefault(group, []).append((slug, title))
    out = []
    for group, items in groups.items():
        lis = []
        for slug, title in items:
            href = f"{root}docs/{slug}/" if slug else f"{root}docs/"
            cur = ' aria-current="page"' if slug == active_slug else ""
            lis.append(
                f'<li><a href="{href}"{cur}>{html_mod.escape(title)}</a></li>'
            )
        out.append(
            f'<div class="group"><span class="grp">{html_mod.escape(group)}</span>'
            f'<ul>{"".join(lis)}</ul></div>'
        )
    return "".join(out)


def site_chrome_top(title: str, description: str, root: str, active: str,
                    url: str = "") -> str:
    def cur(name: str, target: str = "") -> str:
        if name != active:
            return ""
        # aria-current="page" only when the nav link IS this page; on section
        # subpages (docs/faq/ under the Docs link) the link marks the section
        # with "true" so screen readers don't hear two different "current page"
        # links (the top-nav one and the sidebar's).
        return ' aria-current="page"' if url == target else ' aria-current="true"'

    canonical = f"https://danmaxpublishing.github.io/{url}"
    csp = ("default-src 'none'; script-src 'self'; "
           "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
           "media-src 'self'; connect-src 'self'; "
           "form-action https://buttondown.com; base-uri 'none'")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{html_mod.escape(title)}</title>
<meta name="description" content="{html_mod.escape(description)}">
<link rel="canonical" href="{canonical}">
<meta property="og:title" content="{html_mod.escape(title)}">
<meta property="og:description" content="{html_mod.escape(description)}">
<meta property="og:url" content="{canonical}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="DanMaxPublishing">
<meta property="og:image" content="https://danmaxpublishing.github.io/assets/img/og-share.jpg">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#060b14">
<link rel="icon" type="image/png" href="{root}assets/img/favicon.png">
<link rel="stylesheet" href="{root}assets/css/site.css">
</head>
<body data-root="{root}">
<a class="skip-link" href="#main">Skip to content</a>
<nav class="site-nav" aria-label="Main">
  <div class="bar">
    <a class="brand" href="{root}"><img src="{root}assets/img/logo-mark.png" alt="" width="30" height="30">DanMax<span class="pub">Publishing</span></a>
    <button class="nav-toggle" aria-label="Menu" aria-expanded="false" aria-controls="site-menu">☰</button>
    <ul class="nav-links" id="site-menu">
      <li><a href="{root}photo-mode-pro/"{cur('product', 'photo-mode-pro/')}>Photo Mode Pro</a></li>
      <li><a href="{root}docs/"{cur('docs', 'docs/')}>Docs</a></li>
      <li><a href="{root}roadmap/"{cur('roadmap', 'roadmap/')}>Roadmap</a></li>
      <li><a href="{root}support/"{cur('support', 'support/')}>Support</a></li>
      <li><a href="{root}about/"{cur('about', 'about/')}>About</a></li>
      <li class="nav-cta"><a class="btn btn-primary btn-sm" href="{root}photo-mode-pro/#get" data-store-link>Get Photo Mode Pro</a></li>
    </ul>
  </div>
</nav>
"""


def site_chrome_bottom(root: str) -> str:
    return f"""<footer class="site-footer">
  <div class="wrap">
    <div class="cols">
      <div>
        <h2>DanMaxPublishing</h2>
        <p>Unity tools from a solo developer with 10+ years of shipped
        commercial projects. Built, documented and supported to hold up in
        real production.</p>
      </div>
      <div>
        <h2>Product</h2>
        <ul>
          <li><a href="{root}photo-mode-pro/">Photo Mode Pro</a></li>
          <li><a href="{root}demo/">WebGL demo</a></li>
          <li><a href="{root}photo-mode-pro/#gallery">Screenshots</a></li>
          <li><a href="{root}docs/changelog/">Changelog</a></li>
          <li><a href="{root}roadmap/">Roadmap</a></li>
        </ul>
      </div>
      <div>
        <h2>Documentation</h2>
        <ul>
          <li><a href="{root}docs/quick-start/">Quick Start</a></li>
          <li><a href="{root}docs/faq/">FAQ</a></li>
          <li><a href="{root}docs/troubleshooting/">Troubleshooting</a></li>
          <li><a href="{root}docs/support-matrix/">Support Matrix</a></li>
        </ul>
      </div>
      <div>
        <h2>Support</h2>
        <ul>
          <li><a href="mailto:support.dan.max@gmail.com">Email support</a></li>
          <li><a href="https://github.com/danmaxpublishing/danmaxpublishing.github.io/issues" rel="noopener">GitHub Issues</a></li>
          <li><a href="{root}support/">How to get help</a></li>
        </ul>
      </div>
    </div>
    <p class="fineprint">© <span data-year>2026</span> Dan Max · DanMaxPublishing.
    Demo scene art and audio are CC0 (Quaternius, Kenney, Poly Haven, ambientCG,
    OpenGameArt); full attributions ship in the package. This site loads no
    external resources and sets no cookies.</p>
  </div>
</footer>
<script src="{root}assets/js/site.js"></script>
</body>
</html>
"""


def rewrite_links(body: str, slug: str) -> str:
    """Rewrite intra-docs .md links to the generated folder URLs."""

    def repl(m: re.Match) -> str:
        anchor = m.group(3) or ""
        # Strip leading ./ and ../ path segments only; lstrip("./") would eat
        # characters, not prefixes.
        clean = re.sub(r"^(?:\.\./|\./)+", "", m.group(2))
        if clean in MD_TO_SLUG:
            target = MD_TO_SLUG[clean]
            path = f"../{target}/" if target else "../"
            if not slug:  # docs home lives one level up from its children
                path = f"{target}/" if target else "./"
            return f'{m.group(1)}"{path}{anchor}"'
        return m.group(0)

    return re.sub(r'(href=)"([^"#:]+\.md)(#[^"]*)?"', repl, body)


def image_size(path: Path):
    """(width, height), or None when Pillow is not installed."""
    try:
        from PIL import Image
    except ImportError:
        return None
    with Image.open(path) as img:
        return img.size


MAX_SHOT_HEIGHT = 560


def place_images(body: str, src_dir: Path, root: str, page: str,
                 missing: list) -> str:
    """Turn stand-alone images into figures and copy their files to the site."""

    def attr(tag: str, name: str) -> str:
        m = re.search(rf'\b{name}="([^"]*)"', tag)
        return m.group(1) if m else ""

    def repl(m: re.Match) -> str:
        tag = m.group(1)
        name = attr(tag, "src").rsplit("/", 1)[-1]
        src = src_dir / "img" / name
        if not src.is_file():
            missing.append((page, name))
            return ""
        out = REPO / "assets" / "img" / "docs" / name
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, out)
        size = image_size(src)
        # The shown size: natural, but a tall picture is scaled down so it does
        # not push the text off the screen. The lightbox opens the full file.
        fit = min(1.0, MAX_SHOT_HEIGHT / size[1]) if size else 1.0
        dims = (f' width="{round(size[0] * fit)}" height="{round(size[1] * fit)}"'
                if size else "")
        alt, caption = attr(tag, "alt"), attr(tag, "title")
        cap = f"<figcaption>{caption}</figcaption>" if caption else ""
        return (f'<figure class="shot"><img src="{root}assets/img/docs/{name}" '
                f'alt="{alt}"{dims} loading="lazy" decoding="async" '
                f'data-lightbox data-caption="{caption}">{cap}</figure>')

    return re.sub(r"<p>\s*(<img\b[^>]*>)\s*</p>", repl, body)


def extract_toc(body: str) -> list:
    toc = []
    # Attribute order/extras are not guaranteed (attr_list can add classes),
    # so match the id anywhere in the tag.
    for m in re.finditer(
        r'<h([23])\b[^>]*\bid="([^"]+)"[^>]*>(.*?)</h\1>', body, flags=re.S
    ):
        level, hid, inner = m.group(1), m.group(2), m.group(3)
        # Unescape entities so the later html escape doesn't double-encode
        # (e.g. "&amp;" would otherwise render literally as "&amp;").
        text = html_mod.unescape(re.sub(r"<[^>]+>", "", inner))
        text = text.replace("¶", "").strip()
        toc.append((int(level), hid, text))
    return toc


def strip_tags(fragment: str) -> str:
    text = re.sub(r"<[^>]+>", " ", fragment)
    return re.sub(r"\s+", " ", html_mod.unescape(text)).strip()


def trim_words(text: str, limit: int) -> str:
    """Truncate at a word boundary so snippets don't cut mid-word."""
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",.;:")
    return cut + "…"


# The "b" field is match-only (site.js renders titles, never bodies), so it
# indexes the whole section text; the cap only guards against a runaway page
# bloating the JSON.
SEARCH_BODY_LIMIT = 4000


def build_search_entries(body: str, page_title: str, url: str) -> list:
    """One entry per h2 section plus one for the page lead."""
    entries = []
    h2_re = r'<h2\b[^>]*\bid="([^"]+)"[^>]*>(.*?)</h2>'
    parts = re.split(f"({h2_re})", body, flags=re.S)
    # re.split with capture groups inside the wrapper group yields
    # [before, whole-h2, id, inner, section, whole-h2, id, inner, section, ...]
    lead = trim_words(strip_tags(parts[0]), SEARCH_BODY_LIMIT)
    if lead:
        entries.append({"t": page_title, "s": PRODUCT + " docs", "u": url, "b": lead})
    for i in range(1, len(parts), 4):
        hid = parts[i + 1]
        heading = strip_tags(parts[i + 2]).replace("¶", "").strip()
        section_body = trim_words(
            strip_tags(parts[i + 3] if i + 3 < len(parts) else ""), SEARCH_BODY_LIMIT
        )
        entries.append(
            {"t": heading, "s": page_title, "u": f"{url}#{hid}", "b": section_body}
        )
    return entries


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", type=Path, default=DEFAULT_SRC,
                        help="MkDocs docs/ folder to port (default: %(default)s)")
    args = parser.parse_args()

    if not args.src.is_dir():
        parser.error(f"source docs folder not found: {args.src}")

    search_index = []
    missing = []

    for i, (src_rel, slug, title, group) in enumerate(NAV):
        src = args.src / src_rel
        try:
            text = src.read_text(encoding="utf-8")
        except OSError as exc:
            sys.exit(f"error: cannot read {src} (listed in NAV): {exc}")

        md = markdown.Markdown(extensions=MD_EXTENSIONS, extension_configs=MD_CONFIG)
        body = md.convert(text)

        # First h1 becomes the page heading; lift it out of the body.
        h1 = title
        m = re.search(r"<h1[^>]*>(.*?)</h1>", body, flags=re.S)
        if m:
            h1 = strip_tags(m.group(1)).replace("¶", "").strip()
            body = body.replace(m.group(0), "", 1)

        root = "../" if not slug else "../../"
        body = rewrite_links(body, slug)
        body = place_images(body, args.src, root, slug or "index", missing)
        # Wrap tables (with or without attributes) for horizontal scrolling.
        # Code samples can't false-match: markdown entity-escapes them.
        body = re.sub(r"<table(\s[^>]*)?>",
                      r'<div class="table-scroll"><table\1>', body)
        body = body.replace("</table>", "</table></div>")

        url = "docs/" if not slug else f"docs/{slug}/"

        # Meta description: first paragraph of the page proper — admonition
        # boxes (which can open a page) make poor SERP snippets.
        plain = re.sub(r'<div class="admonition.*?</div>', "", body, flags=re.S)
        desc_m = re.search(r"<p>(.*?)</p>", plain, flags=re.S)
        description = (trim_words(strip_tags(desc_m.group(1)), 158) if desc_m
                       else f"{PRODUCT} documentation: {h1}.")

        toc = extract_toc(body)
        toc_html = ""
        if len(toc) >= 2:
            items = "".join(
                f'<li class="h{lv}"><a href="#{hid}">{html_mod.escape(txt)}</a></li>'
                for lv, hid, txt in toc
            )
            toc_html = (
                '<aside class="docs-toc" aria-label="On this page">'
                f'<span class="grp">On this page</span><ul>{items}</ul></aside>'
            )

        prev_html = next_html = ""
        if i > 0:
            p_slug, p_title = NAV[i - 1][1], NAV[i - 1][2]
            p_href = f"{root}docs/{p_slug}/" if p_slug else f"{root}docs/"
            prev_html = (f'<a class="prev" href="{p_href}">'
                         f'<span class="dir">Previous</span>'
                         f'{html_mod.escape(p_title)}</a>')
        if i < len(NAV) - 1:
            n_slug, n_title = NAV[i + 1][1], NAV[i + 1][2]
            n_href = f"{root}docs/{n_slug}/"
            next_html = (f'<a class="next" href="{n_href}">'
                         f'<span class="dir">Next</span>'
                         f'{html_mod.escape(n_title)}</a>')
        pager = (f'<nav class="docs-pager" aria-label="Docs pages">'
                 f"{prev_html}{next_html}</nav>") if (prev_html or next_html) else ""

        page_title = (f"{h1} · {PRODUCT} Documentation" if slug
                      else f"{PRODUCT} Documentation")

        html_out = site_chrome_top(page_title, description, root, "docs", url)
        html_out += f"""<div class="docs-shell">
  <aside class="docs-sidebar" aria-label="Documentation">
    <div class="docs-search">
      <svg class="mag" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
      <input type="search" placeholder="Search docs…" aria-label="Search documentation">
      <div class="results" role="listbox"></div>
    </div>
    {nav_html(slug, root)}
  </aside>
  <main class="docs-article" id="main" tabindex="-1">
    <p class="crumbs"><a href="{root}">Home</a> / <a href="{root}docs/">Docs</a> / {html_mod.escape(group)}</p>
    <h1>{html_mod.escape(h1)}</h1>
{body}
{pager}
  </main>
  {toc_html}
</div>
"""
        html_out += site_chrome_bottom(root)

        out_dir = REPO / "docs" / slug if slug else REPO / "docs"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(html_out, encoding="utf-8")

        search_index.extend(build_search_entries(body, h1, url))
        print(f"built docs/{slug or ''} ({len(body)} bytes)")

    (REPO / "assets" / "search-index.json").write_text(
        json.dumps(search_index, ensure_ascii=False), encoding="utf-8"
    )
    print(f"search index: {len(search_index)} entries")
    for page, name in missing:
        print(f"picture not there yet: {name} (page {page})")


if __name__ == "__main__":
    main()
