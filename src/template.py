"""HTML templates for the Denwix Guides site. Keeps every page identical in look to the
hand-written pages (same header, footer and style.css classes)."""
from __future__ import annotations

import html

SITE = "https://denwix.neocities.org"

_HEADER = """<header class="site">
  <div class="wrap">
    <a class="brand" href="/">Denwix<span>Guides</span></a>
    <nav class="main">
      <a href="/">Home</a>
      <a href="/about.html">About</a>
      <a href="https://denwix.com/free-tools/" rel="noopener">Free tools</a>
    </nav>
  </div>
</header>"""

_FOOTER = """<footer class="site">
  <div class="wrap">
    Written by hand &middot; Tools referenced live at <a href="https://denwix.com/" rel="noopener">denwix.com</a> &middot; Hosted on Neocities.
  </div>
</footer>"""


def _page(title: str, description: str, canonical: str, body: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(description)}">
<link rel="canonical" href="{canonical}">
<link rel="stylesheet" href="/style.css">
</head>
<body>
{_HEADER}

<main>
<div class="wrap">
{body}
</div>
</main>

{_FOOTER}
</body>
</html>
"""


def render_guide(meta: dict, body_html: str) -> str:
    """meta: slug, title, description, kicker, meta_line, lede, (optional) figure_html."""
    canonical = f"{SITE}/guides/{meta['slug']}.html"
    kicker = html.escape(meta.get("kicker", "Guide"))
    meta_line = html.escape(meta.get("meta_line", "A short guide"))
    lede = html.escape(meta.get("lede", ""))
    figure = meta.get("figure_html", "")
    inner = f"""  <span class="kicker">{kicker}</span>
  <h1>{html.escape(meta['title'])}</h1>
  <p class="meta">{meta_line}</p>
  <p class="lede">{lede}</p>
{figure}
{body_html}

  <hr>
  <p><a href="/">&larr; Back to all guides</a></p>"""
    return _page(meta["title"], meta["description"], canonical, inner)


def render_home(guides: list[dict]) -> str:
    cards = []
    for g in guides:
        cards.append(
            f"""    <a class="card" href="/guides/{g['slug']}.html">
      <h3>{html.escape(g['card_title'])}</h3>
      <p>{html.escape(g['card_blurb'])}</p>
    </a>"""
        )
    cards_html = "\n".join(cards)
    body = f"""  <span class="kicker">Hands-on notes</span>
  <h1>Small web tips that actually save you time</h1>
  <p class="lede">No fluff and no reposted listicles. These are short guides I write from my own day-to-day work &mdash; the kind of thing I wish someone had told me earlier.</p>

  <p>Each guide sticks to one job: what to do, the mistake to skip, and a quick way to check your result. Where a free browser tool makes the job faster, I point to one on <a href="https://denwix.com/free-tools/" rel="noopener">Denwix</a> &mdash; all of them run in the browser with nothing to install.</p>

  <div class="cards">
{cards_html}
  </div>

  <div class="tip">
    <strong>Quick one to start:</strong> before you publish any page, open it on your phone first. Most layout and font-size problems show up there long before anyone tells you about them.
  </div>"""
    return _page(
        "Denwix Guides \u2014 Practical Web & Tool Tips",
        "Short, practical guides on images, QR codes, passwords, SEO meta tags, faster websites and cleaner text \u2014 written from hands-on experience.",
        f"{SITE}/",
        body,
    )


def render_sitemap(slugs: list[str]) -> str:
    urls = [f"{SITE}/", f"{SITE}/about.html"] + [f"{SITE}/guides/{s}.html" for s in slugs]
    lines = "\n".join(f"  <url><loc>{u}</loc></url>" for u in urls)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{lines}
</urlset>
"""
