"""HTML templates for the Denwix Guides site. Keeps every page identical in look to the
hand-written pages (same header, footer and style.css classes), and adds SEO head tags
(Open Graph, Twitter, robots) plus JSON-LD schema and a denwix.com social-icon footer row."""
from __future__ import annotations

import html
import json

from .targets import NAME as TARGET, T

SITE = T["site"]
BRAND = T["brand"]
ORG = {"@type": "Organization", "name": "Denwix", "url": "https://denwix.com/"}

# denwix.com footer social accounts, same order as the main site. (label, href, brand colour, svg path)
SOCIAL = [
    ("Facebook", "https://facebook.com/denwix", "#1877F2",
     "M9.101 23.691v-7.98H6.627v-3.667h2.474v-1.58c0-4.085 1.848-5.978 5.858-5.978.401 0 .955.042 1.468.103a8.68 8.68 0 0 1 1.141.195v3.325a8.623 8.623 0 0 0-.653-.036 26.805 26.805 0 0 0-.733-.009c-.707 0-1.259.096-1.675.309a1.686 1.686 0 0 0-.679.622c-.258.42-.374.995-.374 1.752v1.297h3.919l-.386 2.103-.287 1.564h-3.246v8.245C19.396 23.238 24 18.179 24 12.044c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.628 3.874 10.35 9.101 11.647Z"),
    ("Bluesky", "https://bsky.app/profile/denwix.bsky.social", "#0285FF",
     "M12 10.8c-1.087-2.114-4.046-6.053-6.798-7.995C2.566.944 1.561 1.266.902 1.565.139 1.908 0 3.08 0 3.768c0 .69.378 5.65.624 6.479.815 2.736 3.713 3.66 6.383 3.364.136-.02.275-.039.415-.056-.138.022-.276.04-.415.056-3.912.58-7.387 2.005-2.83 7.078 5.013 5.19 6.87-1.113 7.823-4.308.953 3.195 2.05 9.271 7.733 4.308 4.267-4.308 1.172-6.498-2.74-7.078a8.741 8.741 0 0 1-.415-.056c.14.017.279.036.415.056 2.67.297 5.568-.628 6.383-3.364.246-.828.624-5.79.624-6.478 0-.69-.139-1.861-.902-2.206-.659-.298-1.664-.62-4.3 1.24C16.046 4.748 13.087 8.687 12 10.8Z"),
    ("Tumblr", "https://denwix.tumblr.com/", "#36465D",
     "M14.563 24c-5.093 0-7.031-3.756-7.031-6.411V9.747H5.116V6.648c3.63-1.313 4.512-4.596 4.71-6.469C9.84.051 9.941 0 9.999 0h3.517v6.114h4.801v3.633h-4.82v7.47c.016 1.001.375 2.371 2.207 2.371h.09c.631-.02 1.486-.205 1.936-.419l1.156 3.425c-.436.636-2.4 1.374-4.156 1.404h-.178l.011.002z"),
    ("Telegram", "https://t.me/mediainfotainment1", "#26A5E4",
     "M11.944 0A12 12 0 0 0 0 12a12 12 0 0 0 12 12 12 12 0 0 0 12-12A12 12 0 0 0 12 0a12 12 0 0 0-.056 0zm4.962 7.224c.1-.002.321.023.465.14a.506.506 0 0 1 .171.325c.016.093.036.306.02.472-.18 1.898-.962 6.502-1.36 8.627-.168.9-.499 1.201-.82 1.23-.696.065-1.225-.46-1.9-.902-1.056-.693-1.653-1.124-2.678-1.8-1.185-.78-.417-1.21.258-1.91.177-.184 3.247-2.977 3.307-3.23.007-.032.014-.15-.056-.212s-.174-.041-.249-.024c-.106.024-1.793 1.14-5.061 3.345-.48.33-.913.49-1.302.48-.428-.008-1.252-.241-1.865-.44-.752-.245-1.349-.374-1.297-.789.027-.216.325-.437.893-.663 3.498-1.524 5.83-2.529 6.998-3.014 3.332-1.386 4.025-1.627 4.476-1.635z"),
    ("Discord", "https://discord.gg/7phNGrStdx", "#5865F2",
     "M20.317 4.3698a19.7913 19.7913 0 00-4.8851-1.5152.0741.0741 0 00-.0785.0371c-.211.3753-.4447.8648-.6083 1.2495-1.8447-.2762-3.68-.2762-5.4868 0-.1636-.3933-.4058-.8742-.6177-1.2495a.077.077 0 00-.0785-.037 19.7363 19.7363 0 00-4.8852 1.515.0699.0699 0 00-.0321.0277C.5334 9.0458-.319 13.5799.0992 18.0578a.0824.0824 0 00.0312.0561c2.0528 1.5076 4.0413 2.4228 5.9929 3.0294a.0777.0777 0 00.0842-.0276c.4616-.6304.8731-1.2952 1.226-1.9942a.076.076 0 00-.0416-.1057c-.6528-.2476-1.2743-.5495-1.8722-.8923a.077.077 0 01-.0076-.1277c.1258-.0943.2517-.1923.3718-.2914a.0743.0743 0 01.0776-.0105c3.9278 1.7933 8.18 1.7933 12.0614 0a.0739.0739 0 01.0785.0095c.1202.099.246.1981.3728.2924a.077.077 0 01-.0066.1276 12.2986 12.2986 0 01-1.873.8914.0766.0766 0 00-.0407.1067c.3604.698.7719 1.3628 1.225 1.9932a.076.076 0 00.0842.0286c1.961-.6067 3.9495-1.5219 6.0023-3.0294a.077.077 0 00.0313-.0552c.5004-5.177-.8382-9.6739-3.5485-13.6604a.061.061 0 00-.0312-.0286zM8.02 15.3312c-1.1825 0-2.1569-1.0857-2.1569-2.419 0-1.3332.9555-2.4189 2.157-2.4189 1.2108 0 2.1757 1.0952 2.1568 2.419 0 1.3332-.9555 2.4189-2.1569 2.4189zm7.9748 0c-1.1825 0-2.1569-1.0857-2.1569-2.419 0-1.3332.9554-2.4189 2.1569-2.4189 1.2108 0 2.1757 1.0952 2.1568 2.419 0 1.3332-.946 2.4189-2.1568 2.4189Z"),
    ("WhatsApp", "https://wa.me/923128299940", "#25D366",
     "M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413Z"),
]


def _social_html() -> str:
    links = []
    for label, href, color, path in SOCIAL:
        links.append(
            f'    <a class="soc" href="{href}" target="_blank" rel="noopener" title="{label}" '
            f'style="--c:{color}"><span class="sr">{label}</span>'
            f'<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">'
            f'<path fill="currentColor" d="{path}"/></svg></a>'
        )
    return '  <div class="social">\n' + "\n".join(links) + "\n  </div>"


_HEADER = """<header class="site">
  <div class="wrap">
    <a class="brand" href="/">{BA}<span>{BB}</span></a>
    <nav class="main">
      <a href="/">Home</a>
      <a href="/about.html">About</a>
      <a href="https://denwix.com/free-tools/" rel="noopener">Free tools</a>
    </nav>
  </div>
</header>""".replace("{BA}", T["brand_a"]).replace("{BB}", T["brand_b"])

NOTE = "" if TARGET in ("pages", "huggingface", "quarto") else "Written by hand &middot; "

_FOOTER = f"""<footer class="site">
  <div class="wrap">
{_social_html()}
    <p class="ft-note">{NOTE}Tools referenced live at <a href="https://denwix.com/" rel="noopener">denwix.com</a> &middot; Hosted on {T['host']}.</p>
  </div>
</footer>"""


def _ld(obj) -> str:
    return ('<script type="application/ld+json">'
            + json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "</script>")


def _head_extra(title: str, description: str, canonical: str, og_type: str,
                image: str | None, schema) -> str:
    tw_card = "summary_large_image" if image else "summary"
    tags = [
        '<meta name="robots" content="index, follow, max-image-preview:large">',
        f'<meta property="og:type" content="{og_type}">',
        f'<meta property="og:site_name" content="{html.escape(BRAND)}">',
        f'<meta property="og:title" content="{html.escape(title)}">',
        f'<meta property="og:description" content="{html.escape(description)}">',
        f'<meta property="og:url" content="{canonical}">',
        f'<meta name="twitter:card" content="{tw_card}">',
        f'<meta name="twitter:title" content="{html.escape(title)}">',
        f'<meta name="twitter:description" content="{html.escape(description)}">',
    ]
    if image:
        tags.append(f'<meta property="og:image" content="{image}">')
        tags.append(f'<meta name="twitter:image" content="{image}">')
    tags.append(_ld(schema))
    return "\n".join(tags)


def _page(title: str, description: str, canonical: str, body: str, head_extra: str = "") -> str:
    extra = ("\n" + head_extra) if head_extra else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(description)}">
<link rel="canonical" href="{canonical}">
<link rel="stylesheet" href="/style.css">{extra}
</head>
<body class="t-{TARGET}">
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
    """meta: slug, title, description, kicker, meta_line, lede, optional figure_html, keyphrase, date, og_image."""
    canonical = f"{SITE}/guides/{meta['slug']}.html"
    kicker = html.escape(meta.get("kicker", "Guide"))
    meta_line = html.escape(meta.get("meta_line", "A short guide"))
    lede = html.escape(meta.get("lede", ""))
    figure = meta.get("figure_html", "")
    image = meta.get("og_image")
    date = meta.get("date")

    article = {
        "@context": "https://schema.org",
        "@type": "TechArticle",
        "headline": meta["title"][:110],
        "description": meta["description"],
        "url": canonical,
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
        "inLanguage": "en",
        "author": ORG,
        "publisher": ORG,
    }
    if meta.get("keyphrase"):
        article["keywords"] = meta["keyphrase"]
    if date:
        article["datePublished"] = date
        article["dateModified"] = date
    if image:
        article["image"] = {"@type": "ImageObject", "url": image, "caption": meta["title"]}
    breadcrumb = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": T["section"], "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 3, "name": meta["title"], "item": canonical},
        ],
    }
    head_extra = _head_extra(meta["title"], meta["description"], canonical, "article", image,
                             [article, breadcrumb])

    inner = f"""  <span class="kicker">{kicker}</span>
  <h1>{html.escape(meta['title'])}</h1>
  <p class="meta">{meta_line}</p>
  <p class="lede">{lede}</p>
{figure}
{body_html}

  <hr>
  <p><a href="/">{T['back']}</a></p>"""
    return _page(meta["title"], meta["description"], canonical, inner, head_extra)


HOME_LATEST = 10   # newest cards on the home page; the rest live on archive + topic pages
PER_PAGE = 20      # cards per archive / topic page


def _cards(guides: list[dict]) -> str:
    out = []
    for g in guides:
        out.append(
            f"""    <a class="card" href="/guides/{g['slug']}.html">
      <h3>{html.escape(g['card_title'])}</h3>
      <p>{html.escape(g['card_blurb'])}</p>
    </a>"""
        )
    return "\n".join(out)


def _topics_html(topics: list[dict]) -> str:
    if not topics:
        return ""
    chips = "\n".join(
        f'    <a class="chip" href="/topics/{t["slug"]}.html">{html.escape(t["name"])} <span>{t["count"]}</span></a>'
        for t in topics)
    return f'  <nav class="chips" aria-label="Topics">\n{chips}\n  </nav>'


def page_url(base: str, page: int) -> str:
    return f"/{base}.html" if page == 1 else f"/{base}-{page}.html"


def _pager(base: str, page: int, pages: int) -> str:
    if pages <= 1:
        return ""
    parts = []
    if page > 1:
        parts.append(f'<a href="{page_url(base, page - 1)}" rel="prev">&larr; Newer</a>')
    # windowed: first, last and two either side of the current page, gaps shown as an ellipsis
    show = sorted({1, pages, *range(max(1, page - 2), min(pages, page + 2) + 1)})
    prev_p = 0
    for p in show:
        if p - prev_p > 1:
            parts.append('<span class="gap" aria-hidden="true">&hellip;</span>')
        prev_p = p
        if p == page:
            parts.append(f'<span aria-current="page">{p}</span>')
        else:
            parts.append(f'<a href="{page_url(base, p)}">{p}</a>')
    if page < pages:
        parts.append(f'<a href="{page_url(base, page + 1)}" rel="next">Older &rarr;</a>')
    return '  <nav class="pager" aria-label="Pages">' + "".join(parts) + "</nav>"


def render_list(base: str, kicker: str, heading: str, lede: str, description: str,
                guides: list[dict], page: int, pages: int, topics: list[dict]) -> str:
    """An archive or topic listing page (one page of cards + pager + topic chips)."""
    sec = T["section"].lower()
    title = heading + (f" \u2014 page {page}" if page > 1 else "") + f" | {BRAND}"
    canonical = f"{SITE}{page_url(base, page)}"
    body = f"""  <span class="kicker">{html.escape(kicker)}</span>
  <h1>{html.escape(heading)}{f' <small>page {page}</small>' if page > 1 else ''}</h1>
  <p class="lede">{html.escape(lede)}</p>

  <div class="cards"{f' style="counter-reset:lesson {(page - 1) * PER_PAGE}"' if page > 1 else ''}>
{_cards(guides)}
  </div>

{_pager(base, page, pages)}

  <h2 class="topics-h">Browse by topic</h2>
{_topics_html(topics)}

  <p class="all-link"><a href="/archive.html">All {sec}</a> &middot; <a href="/">Home</a></p>"""
    schema = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": title,
        "description": description,
        "url": canonical,
        "inLanguage": "en",
        "isPartOf": {"@type": "WebSite", "name": BRAND, "url": f"{SITE}/"},
        "publisher": ORG,
    }
    head_extra = _head_extra(title, description, canonical, "website", None, schema)
    return _page(title, description, canonical, body, head_extra)


def render_home(guides: list[dict], topics: list[dict] | None = None, total: int | None = None) -> str:
    total = len(guides) if total is None else total
    sec = T["section"].lower()
    cards_html = _cards(guides[:HOME_LATEST])
    more = (f'\n  <p class="all-link"><a href="/archive.html">See all {total} {sec} &rarr;</a></p>'
            if total > HOME_LATEST else "")
    topics_block = (f'\n\n  <h2 class="topics-h">Browse by topic</h2>\n{_topics_html(topics)}'
                    if topics else "")
    if TARGET in EXTRA:
        x = EXTRA[TARGET]
        body = f"""  <span class="kicker">{x['kicker']}</span>
  <h1>{x['h1']}</h1>
  <p class="lede">{x['lede']}</p>

  <p>{x['intro']}</p>

  <div class="cards">
{cards_html}
  </div>{more}{topics_block}

  <div class="tip">
    {x['tip']}
  </div>"""
        title, description = x["title"], x["description"]
    elif TARGET == "surge":
        body = f"""  <span class="kicker">Task recipes</span>
  <h1>Step-by-step recipes for everyday web jobs</h1>
  <p class="lede">Each recipe lists what you need, the steps in order, and what the result should look like.</p>

  <p>Pick the job in front of you, gather the few things the recipe asks for, and follow along. Most recipes use a free browser tool from <a href="https://denwix.com/free-tools/" rel="noopener">Denwix</a>, so there is nothing to install and no account to make.</p>

  <div class="cards">
{cards_html}
  </div>{more}{topics_block}

  <div class="tip">
    <strong>Before you start:</strong> keep a copy of the original file or text. If a step goes wrong, you can begin again in seconds.
  </div>"""
        title = "Denwix Recipes \u2014 Step-by-Step Recipes for Web Tasks"
        description = ("Short task recipes for images, SEO tags, passwords, data formats and page speed: "
                       "what you need, the steps, and the result to expect.")
    elif TARGET == "cloudflare":
        body = f"""  <span class="kicker">Free lessons</span>
  <h1>Learn the small web skills that save hours</h1>
  <p class="lede">Short lessons with one real example each, so you can follow along and finish the job today.</p>

  <p>Every lesson covers one task: what it means, how to do it, and how to tell it worked. When a free browser tool makes a step easier, the lesson uses one from <a href="https://denwix.com/free-tools/" rel="noopener">Denwix</a>. You never need an account or an install.</p>

  <div class="cards">
{cards_html}
  </div>{more}{topics_block}

  <div class="tip">
    <strong>How to use these lessons:</strong> keep the tool open in a second tab and try each step as you read. You will remember it far better.
  </div>"""
        title = "Denwix Handbook \u2014 Free Lessons on Everyday Web Tasks"
        description = ("Free, beginner-friendly lessons on images, SEO tags, security, data formats and page speed, "
                       "each built around one real example you can follow.")
    elif TARGET == "firebase":
        body = f"""  <span class="kicker">Quick fixes</span>
  <h1>Short notes for the web jobs that keep going wrong</h1>
  <p class="lede">Each note starts with a real problem, then gives the fix and a fast way to check it worked.</p>

  <p>These are working notes, not long articles. Pick the problem you have, read two minutes, and get back to work. When a free browser tool does the fix faster, the note links to one on <a href="https://denwix.com/free-tools/" rel="noopener">Denwix</a>. Every tool there runs in your browser, with no sign-up.</p>

  <div class="cards">
{cards_html}
  </div>{more}{topics_block}

  <div class="tip">
    <strong>One habit worth keeping:</strong> change one thing at a time, then test. When two fixes go in together, you never learn which one helped.
  </div>"""
        title = "Denwix Notes \u2014 Quick Fixes for Everyday Web Problems"
        description = ("Short problem-and-fix notes on images, QR codes, passwords, SEO tags, page speed "
                       "and text cleanup, each with a quick way to check the result.")
    else:
        body = f"""  <span class="kicker">Hands-on notes</span>
  <h1>Small web tips that actually save you time</h1>
  <p class="lede">No fluff and no reposted listicles. These are short guides I write from my own day-to-day work &mdash; the kind of thing I wish someone had told me earlier.</p>

  <p>Each guide sticks to one job: what to do, the mistake to skip, and a quick way to check your result. Where a free browser tool makes the job faster, I point to one on <a href="https://denwix.com/free-tools/" rel="noopener">Denwix</a> &mdash; all of them run in the browser with nothing to install.</p>

  <div class="cards">
{cards_html}
  </div>{more}{topics_block}

  <div class="tip">
    <strong>Quick one to start:</strong> before you publish any page, open it on your phone first. Most layout and font-size problems show up there long before anyone tells you about them.
  </div>"""
        title = "Denwix Guides \u2014 Practical Web & Tool Tips"
        description = ("Short, practical guides on images, QR codes, passwords, SEO meta tags, faster websites "
                       "and cleaner text \u2014 written from hands-on experience.")
    website = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": BRAND,
        "url": f"{SITE}/",
        "description": description,
        "publisher": ORG,
        "inLanguage": "en",
    }
    head_extra = _head_extra(title, description, f"{SITE}/", "website", None, website)
    return _page(title, description, f"{SITE}/", body, head_extra)


_DX = '<a href="https://denwix.com/free-tools/" rel="noopener">Denwix</a>'
EXTRA = {
    "pages": {
        "kicker": "Decide first", "h1": "Plays for choosing the right fix on the web",
        "lede": "Each play starts with a choice you have to make and ends with a clear next step.",
        "intro": f"Which format, which setting, which order? Every play takes one of these questions, compares the options and says which one fits which case. Most plays use a free browser tool from {_DX}, with no account needed.",
        "tip": "<strong>In a hurry?</strong> Read the table in the play first. It shows the options side by side.",
        "title": "Denwix Playbook \u2014 Choose the Right Fix for Web Tasks",
        "description": "Decision guides for images, SEO tags, security, data formats and page speed: the options compared and the one that fits your case.",
        "about": ["A guide that lists ten options still leaves you with the hard part, which is choosing one. The plays on this site start there.",
                  "Each play names the situation, compares the options in a small table and gives one clear pick for each case. It also says when a tool is the wrong choice."],
    },
    "huggingface": {
        "kicker": "Learn by doing", "h1": "Small exercises for everyday web jobs",
        "lede": "Each exercise gives you a task, the steps and a way to check your own answer.",
        "intro": f"You learn a tool faster when you use it. Copy the sample, try the task, then compare your result with the check at the end. The exercises use free browser tools from {_DX}, so there is nothing to install.",
        "tip": "<strong>Stuck on a step?</strong> Change one thing, run it again and see what moved. That answers most questions.",
        "title": "Denwix Exercises \u2014 Practice Everyday Web Tasks",
        "description": "Short practice exercises for images, text, SEO tags, passwords and data formats, each with a sample, clear steps and a way to check.",
        "about": ["Reading about a task is not the same as doing it. This site gives you small things to try, each about ten minutes long.",
                  "Every exercise has a sample to copy, a task, the steps and a check. You can repeat it later with your own file or text."],
    },
    "quarto": {
        "kicker": "Look it up", "h1": "Reference sheets for everyday web jobs",
        "lede": "Settings, terms and common errors on one page each, ready to look up while you work.",
        "intro": f"Keep a sheet open next to your work and jump to the row you need. Each sheet covers one task and points to a free browser tool from {_DX} where that helps.",
        "tip": "<strong>Looking for one word?</strong> Press Ctrl + F on a sheet and type the setting or the error you see.",
        "title": "Denwix Reference \u2014 Look-Up Sheets for Web Tasks",
        "description": "Quick reference sheets on image formats, SEO tags, security, data formats and page speed: settings, terms and common errors in tables.",
        "about": ["Some questions come back every month: what does this setting do, and why does this error show up? The sheets on this site answer them in one place.",
                  "A sheet has short entries and at least one table. It is made for looking things up, so you do not have to read it from top to bottom."],
    },
}


def render_about() -> str:
    x = EXTRA[TARGET]
    paras = "\n\n".join(f"  <p>{p}</p>" for p in x["about"])
    body = f"""  <span class="kicker">About</span>
  <h1>About {BRAND}</h1>
  <p class="lede">{x['lede']}</p>

{paras}

  <p>The tools named here come from <a href="https://denwix.com/" rel="noopener">Denwix</a>, which also runs this site. They are free and need no account.</p>"""
    desc = f"What {BRAND} is, how each page is laid out, and which free browser tools it uses."
    title = f"About {BRAND}"
    url = f"{SITE}/about.html"
    page = {"@context": "https://schema.org", "@type": "AboutPage", "name": title, "url": url, "description": desc, "publisher": ORG, "inLanguage": "en"}
    return _page(title, desc, url, body, _head_extra(title, desc, url, "website", None, page))


def render_404() -> str:
    sec = T["section"].lower()
    body = f"""  <span class="kicker">404</span>
  <h1>That page is not here</h1>
  <p class="lede">The link may be old or mistyped.</p>
  <p><a href="/">Go to all {sec}</a> or browse the {_DX} tools.</p>"""
    return _page(f"Page not found \u2014 {BRAND}", "This page could not be found.", f"{SITE}/", body)


def render_sitemap(slugs: list[str], list_pages: list[str] | None = None) -> str:
    urls = ([f"{SITE}/", f"{SITE}/about.html"] + [f"{SITE}/{p}" for p in (list_pages or [])]
            + [f"{SITE}/guides/{s}.html" for s in slugs])
    lines = "\n".join(f"  <url><loc>{u}</loc></url>" for u in urls)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{lines}
</urlset>
"""
